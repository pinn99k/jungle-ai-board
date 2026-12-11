// data-ajax-form 속성이 붙은 폼을 AJAX로 제출하고, 성공하면 페이지를 새로고침해요.
// 실패하면 폼 안의 [data-form-error] 칸에 서버가 보낸 message를 보여줘요.
$(document).on('submit', 'form[data-ajax-form]', function (e) {
    e.preventDefault();                                   // 기본 제출(페이지 이동) 막기

    const $form = $(this);
    const $button = $form.find('[type="submit"]');
    const $error = $form.find('[data-form-error]');

    $button.prop('disabled', true);                       // 응답이 올 때까지 중복 제출 막기
    $error.addClass('d-none').text('');

    $.ajax({
        url: $form.attr('action'),                        // 폼의 action 주소 그대로 사용
        method: 'POST',
        data: $form.serialize(),                          // name 속성 기준으로 title=...&body=... 생성
    }).done(function () {
        location.reload();                                // 성공하면 새로고침
    }).fail(function (xhr) {
        const message = xhr.responseJSON?.message
            || $form.data('error-message')                // 폼의 data-error-message 값
            || '요청을 처리하지 못했습니다.';
        $error.text(message).removeClass('d-none');
        $button.prop('disabled', false);
    });
});
