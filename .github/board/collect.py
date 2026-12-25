"""광고 현황을 읽어 잠근 data.json 으로 쓴다(읽기만). 설정은 전부 비밀값 BOARD_CONFIG 에서 온다.
이 저장소의 실행 기록은 공개라 이름·숫자·오류 본문을 출력하지 않는다."""
import base64, hashlib, hmac, json, os, sys, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

LOW = 3000  # 이보다 적으면 「충전」 표시
FIELDS = json.dumps(["impCnt", "clkCnt", "salesAmt", "avgRnk"])


def api(method, uri, customer, params=None):
    ts = str(int(time.time() * 1000))
    sig = base64.b64encode(hmac.new(C["secret"].encode(), f"{ts}.{method}.{uri}".encode(), hashlib.sha256).digest()).decode()
    url = "https://api.searchad.naver.com" + uri + ("?" + urllib.parse.urlencode(params) if params else "")
    req = urllib.request.Request(url, method=method, headers={
        "X-Timestamp": ts, "X-API-KEY": C["access"], "X-Customer": str(customer), "X-Signature": sig})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def state(money, lock, camps, groups, imp):
    if not camps: return "bad", "광고가 꺼져 있어요"
    if lock or money < 100: return "bad", "돈이 떨어져서 멈췄어요"
    why = {x["statusReason"] for x in camps + groups}
    if not any(g["statusReason"] == "ELIGIBLE" for g in groups) or not any(c["statusReason"] == "ELIGIBLE" for c in camps):
        if any("BUDGET" in w for w in why): return "wait", "오늘 쓸 돈을 다 썼어요"
        if any("DISAPPROVED" in w for w in why): return "bad", "네이버 심사에 걸렸어요"
        if any("REVIEW" in w or "PENDING" in w for w in why): return "wait", "네이버 심사 중이에요"
        return "bad", "광고가 멈춰 있어요"
    return ("ok", "잘 뜨고 있어요") if imp else ("wait", "오늘은 아직 노출이 없어요")


def one(account, days):
    q = account["adAccount"]; cid = str(q["masterCustomerId"]); name = C["names"].get(cid, q["name"])
    try:
        b = api("GET", "/billing/bizmoney", cid)
        camps = [k for k in api("GET", "/ncc/campaigns", cid) if k["campaignTp"] == "PLACE" and not k["userLock"]]
        groups = [g for k in camps for g in api("GET", "/ncc/adgroups", cid, {"nccCampaignId": k["nccCampaignId"]}) if not g["userLock"]]
        day = {d: [0, 0, 0, 0] for d in days}  # 노출, 클릭, 쓴 돈, 순위×노출
        for k in camps:
            r = api("GET", "/stats", cid, {"id": k["nccCampaignId"], "fields": FIELDS, "timeIncrement": "1",
                                           "timeRange": json.dumps({"since": days[0], "until": days[-1]})})
            for s in r["data"]:
                v = day[s["dateStart"]]
                v[0] += s["impCnt"]; v[1] += s["clkCnt"]; v[2] += s["salesAmt"]; v[3] += s["avgRnk"] * s["impCnt"]
        out = [{"d": d, "imp": v[0], "clk": v[1], "won": round(v[2]), "rank": round(v[3] / v[0], 1) if v[0] else None} for d, v in day.items()]
        lv, msg = state(b["bizmoney"], b["budgetLock"], camps, groups, out[-1]["imp"])
        return {"name": name, "money": round(b["bizmoney"]), "low": b["bizmoney"] < LOW, "lv": lv, "msg": msg, "days": out}
    except Exception as e:
        print("한 곳 읽기 실패:", type(e).__name__, getattr(e, "code", ""))
        return {"name": name, "lv": "err", "msg": "이번엔 못 읽었어요"}


def main(path):
    now = datetime.now(timezone(timedelta(hours=9)))
    days = [(now - timedelta(i)).strftime("%Y-%m-%d") for i in range(6, -1, -1)]
    accounts = [x for x in api("GET", "/ad-accounts", C["customer"])["content"] if str(x["adAccount"]["masterCustomerId"]) not in C["skip"]]
    with ThreadPoolExecutor(3) as p:
        rows = list(p.map(lambda x: one(x, days), accounts))
    good = sum(r["lv"] != "err" for r in rows)
    print(f"읽음 {good}/{len(rows)}")
    if not good: sys.exit("전부 실패 — 새로 올리지 않음")
    order = {"bad": 0, "err": 1, "wait": 2, "ok": 3}
    rows.sort(key=lambda r: (order[r["lv"]], not r.get("low"), -(r["days"][-1]["imp"] if "days" in r else 0)))
    iv = os.urandom(12); k = C["board"]
    ct = AESGCM(base64.urlsafe_b64decode(k + "=" * (-len(k) % 4))).encrypt(
        iv, json.dumps({"at": now.isoformat(timespec="seconds"), "title": C.get("title", ""), "rows": rows}, ensure_ascii=False).encode(), None)
    with open(path, "w") as f:
        json.dump({"iv": base64.b64encode(iv).decode(), "ct": base64.b64encode(ct).decode()}, f)


if __name__ == "__main__":
    try:
        C = json.loads(os.environ["BOARD_CONFIG"])
        main(sys.argv[1])
    except Exception as e:
        sys.exit(f"멈춤: {type(e).__name__} {getattr(e, 'code', '')}")
