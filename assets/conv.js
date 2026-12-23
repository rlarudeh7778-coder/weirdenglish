/* 네이버 검색광고 전환 추적(신 스크립트 wcs.trans) — 첫 화면과 지점 페이지가 함께 쓰는 한 곳(2026-12-21).
   AD_KEY = 검색광고 [도구 > 전환추적](2026-03-30 전 이름 「프리미엄 로그 분석」)의 「네이버공통키」(바로 위에서 부르는 네이버 애널리틱스 ID 와 다른 값).
   비어 있으면 아무것도 보내지 않는다. 보내는 것: 신청 완료 = lead(app.js 가 weConv('lead')), 카카오 상담 누름 = custom001(여기서).
   wcslog.js 와 애널리틱스 줄 다음에 불러야 한다(공통 스크립트가 전환보다 먼저 — 네이버 가이드). */
(function () {
  var AD_KEY = 's_48037be3d02a';   // 12-23 발급(새 계정 wjdgnswjd32871 전환추적)
  window.weConv = function () {};
  if (!AD_KEY || !window.wcs) return;
  wcs_add['wa'] = AD_KEY;
  wcs.inflow('weirdenglish.co.kr');
  wcs_do();
  window.weConv = function (type) { wcs.trans({ type: type }); };
  document.addEventListener('click', function (e) {
    if (e.target.closest && e.target.closest('a[href*="pf.kakao.com"]')) window.weConv('custom001');
  });
})();
