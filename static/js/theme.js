// 헤더의 테마 전환 버튼: 누를 때마다 라이트/다크를 바꾸고, 고른 값을 localStorage에 저장해요.
// 처음 테마를 정하는 코드는 깜빡임을 막으려고 index.html의 <head>에 따로 있어요.
(function () {
    const root = document.documentElement;
    const $button = $('[data-theme-toggle]');
    const systemDark = window.matchMedia('(prefers-color-scheme: dark)');

    function currentTheme() {
        return root.getAttribute('data-bs-theme') === 'dark' ? 'dark' : 'light';
    }

    function applyTheme(theme) {
        root.setAttribute('data-bs-theme', theme);
        const label = theme === 'dark' ? '라이트 모드로 전환' : '다크 모드로 전환';
        $button.attr({ 'aria-label': label, title: label });  // 화면 낭독기와 마우스 툴팁용
    }

    $button.on('click', function () {
        const next = currentTheme() === 'dark' ? 'light' : 'dark';
        applyTheme(next);
        try { localStorage.setItem('theme', next); } catch (e) {}
    });

    // 버튼으로 고른 적이 없으면, 보는 도중 시스템 설정이 바뀔 때도 따라가요
    systemDark.addEventListener('change', function (e) {
        let saved = null;
        try { saved = localStorage.getItem('theme'); } catch (err) {}
        if (!saved) applyTheme(e.matches ? 'dark' : 'light');
    });

    applyTheme(currentTheme());
})();
