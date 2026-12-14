// AI 질문 탭과 AI 에이전트 탭이 같이 써요: 폼의 action 주소로 질문을 보내고, 대화를 말풍선으로 보여줘요.
// 응답에 sources(RAG 참고 글)가 있으면 글 링크를, steps(에이전트 도구 호출)가 있으면 호출 목록을 붙여요.
// 질문과 답변은 모두 .text()로 넣어요. HTML로 해석되지 않아서 태그가 섞여 와도 안전해요.
(function () {
    const $form = $('[data-rag-form]');
    if (!$form.length) return;

    const $log = $('[data-chat-log]');
    const $input = $form.find('[name="query"]');
    const $button = $form.find('[type="submit"]');
    const postUrl = $form.data('post-url');              // 게시글 상세 주소의 앞부분 ("/posts")

    function scrollToBottom() {
        $log.scrollTop($log[0].scrollHeight);
    }

    // role: 'user'(오른쪽, 파란 말풍선) 또는 'bot'(왼쪽, 회색 말풍선)
    function addBubble(role, text) {
        const $text = $('<div class="chat-text">').text(text);
        const $bubble = $('<div class="chat-bubble">').append($text);
        $('<div class="chat-row">').addClass(role).append($bubble).appendTo($log);
        scrollToBottom();
        return $bubble;
    }

    // 답변 아래에 참고한 글 링크를 붙여요
    function addSources($bubble, sources) {
        if (!sources || !sources.length) return;

        const $box = $('<div class="chat-sources">')
            .append($('<div class="chat-sources-label">').text('참고한 글'));

        sources.forEach(function (s) {
            const $link = $('<a>').attr('href', postUrl + '/' + s.post_id).text(s.title);
            const $score = $('<span class="chat-score">').text(s.score.toFixed(2));
            $('<div class="chat-source">').append($link, ' ', $score).appendTo($box);
        });
        $bubble.append($box);
    }

    // AI 에이전트 탭: 답변 아래에 에이전트가 부른 MCP 도구와 인자를 순서대로 붙여요
    function addSteps($bubble, steps) {
        if (!steps || !steps.length) return;

        const $box = $('<div class="chat-sources">')
            .append($('<div class="chat-sources-label">').text('사용한 도구'));

        steps.forEach(function (s, i) {
            const args = Object.entries(s.args || {})
                .map(([key, value]) => key + '=' + JSON.stringify(value))
                .join(', ');
            const $step = $('<div class="chat-step">')
                .append($('<span class="chat-score">').text((i + 1) + '. '))
                .append($('<code>').text(s.tool + '(' + args + ')'));
            if (s.is_error) $step.append($('<span class="text-danger ms-1">').text('실패'));
            $step.appendTo($box);
        });
        $bubble.append($box);
    }

    function setBusy(busy) {
        $input.prop('disabled', busy);
        $button.prop('disabled', busy);
    }

    $form.on('submit', function (e) {
        e.preventDefault();                               // 페이지 이동 없이 AJAX로 보내기

        const query = $input.val().trim();
        if (!query) return;

        addBubble('user', query);
        $input.val('');
        setBusy(true);

        // 답변이 올 때까지 점 세 개가 움직이는 말풍선을 보여줘요
        const $answer = addBubble('bot', '');
        $answer.addClass('is-pending')
            .find('.chat-text')
            .attr('aria-label', '답변을 만들고 있어요')
            .html('<span class="typing-dot"></span><span class="typing-dot"></span><span class="typing-dot"></span>');

        $.ajax({
            url: $form.attr('action'),
            method: 'POST',
            data: { query: query },
        }).done(function (res) {
            $answer.find('.chat-text').removeAttr('aria-label').text(res.answer);
            addSources($answer, res.sources);             // AI 질문 탭 (RAG)
            addSteps($answer, res.steps);                 // AI 에이전트 탭 (MCP)
        }).fail(function (xhr) {
            const message = xhr.responseJSON?.message || '답변을 가져오지 못했어요. 잠시 후 다시 시도해주세요.';
            $answer.addClass('is-error').find('.chat-text').removeAttr('aria-label').text(message);
        }).always(function () {
            $answer.removeClass('is-pending');
            setBusy(false);
            scrollToBottom();
            $input.trigger('focus');
        });
    });
})();
