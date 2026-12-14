// 글쓰기 페이지의 "AI 초안 받기" 버튼
// 제목 칸을 주제(topic)로, 내용 칸을 메모(notes)로 /api/posts/draft에 보내고,
// 받은 초안으로 제목·본문 뼈대·태그를 채워요. 채우기 전 값은 저장해 두었다가 "되돌리기"로 복원해요.

let draftBackup = null;                                   // 초안을 채우기 직전의 입력값

$(document).on('click', '[data-draft-button]', function () {
    const $button = $(this);
    const $form = $button.closest('form');
    const $title = $form.find('[name="title"]');
    const $body = $form.find('[name="body"]');
    const $tags = $form.find('[name="tags"]');
    const $error = $form.find('[data-draft-error]');
    const $status = $form.find('[data-draft-status]');

    $error.addClass('d-none').text('');
    $status.addClass('d-none');

    const topic = $title.val().trim();
    const notes = $body.val().trim();
    if (!topic) {
        $error.text('제목 칸에 쓰고 싶은 주제를 먼저 적어 주세요.').removeClass('d-none');
        $title.trigger('focus');
        return;
    }

    setLoading($form, true);

    $.ajax({
        url: $button.data('draft-url'),
        method: 'POST',
        data: { topic: topic, notes: notes },
    }).done(function (draft) {
        draftBackup = { title: $title.val(), body: $body.val(), tags: $tags.val() };

        // 본문은 일반 텍스트로 보여주므로 마크다운 대신 번호 + 빈 줄로 뼈대를 만들어요
        const skeleton = draft.outline.map((section, i) => `${i + 1}. ${section}\n\n`).join('').trimEnd();

        $title.val(draft.title);
        // 메모가 있었다면 지우지 않고, 그 아래에 뼈대를 붙여요
        $body.val(notes ? `${notes}\n\n${skeleton}` : skeleton);
        $tags.val(mergeTags($tags.val(), draft.tags));

        $status.removeClass('d-none');
    }).fail(function (xhr) {
        const message = xhr.responseJSON?.message || '초안을 만들지 못했어요. 잠시 후 다시 시도해주세요.';
        $error.text(message).removeClass('d-none');
    }).always(function () {
        setLoading($form, false);
    });
});

// 되돌리기: 초안을 채우기 직전 값으로 복원
$(document).on('click', '[data-draft-undo]', function () {
    const $form = $(this).closest('form');
    if (draftBackup) {
        $form.find('[name="title"]').val(draftBackup.title);
        $form.find('[name="body"]').val(draftBackup.body);
        $form.find('[name="tags"]').val(draftBackup.tags);
        draftBackup = null;
    }
    $form.find('[data-draft-status]').addClass('d-none');
});

// 요청 중에는 초안 버튼과 "글 올리기" 버튼을 모두 막고, 버튼에 스피너를 보여줘요
function setLoading($form, loading) {
    $form.find('[data-draft-button], [type="submit"]').prop('disabled', loading);
    $form.find('[data-draft-spinner]').toggleClass('d-none', !loading);
    $form.find('[data-draft-label]').text(loading ? '생성 중…' : 'AI 초안 받기');
}

// 사용자가 이미 적은 태그를 앞에 두고, 제안 태그 중 겹치지 않는 것만 뒤에 붙여요
function mergeTags(current, suggested) {
    const tags = current.split(',').map(t => t.trim()).filter(Boolean);
    const seen = new Set(tags.map(t => t.toLowerCase()));
    for (const tag of suggested) {
        if (!seen.has(tag.toLowerCase())) {
            tags.push(tag);
            seen.add(tag.toLowerCase());
        }
    }
    return tags.join(', ');
}
