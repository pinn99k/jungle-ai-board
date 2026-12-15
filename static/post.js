// 상세 화면: 글 하나와 댓글을 그린다. 댓글을 달면 댓글 목록만 다시 그린다 (Q11 부분 갱신).

const postId = Number(location.pathname.split("/").pop());
const $ = (id) => document.getElementById(id);

/** 댓글 하나를 목록 한 줄로 만든다. */
function commentItem(c) {
  const li = el("li");
  li.append(el("strong", c.author), el("span", formatDate(c.created_at), "date"), el("p", c.body));
  return li;
}

/** 댓글 수 표시를 지금 목록 길이에 맞춘다. */
function updateCount() {
  $("comment-count").textContent = $("comments").children.length;
}

/** 글을 불러와 화면을 채운다. 없는 글이면 서버 메시지("글이 없습니다")를 보여 준다. */
async function loadPost() {
  try {
    const post = await api(`/api/posts/${postId}`);
    document.title = `${post.title} · AI 게시판`;
    $("title").textContent = post.title;
    $("author").textContent = post.author;
    $("date").textContent = formatDate(post.created_at);
    $("tags").append(tagList(post.tags));
    $("body").textContent = post.body;
    $("comments").append(...post.comments.map(commentItem));
    updateCount();
    $("post").hidden = false;
  } catch (e) {
    showMessage($("message"), e.message);
  }
}

/** 댓글 폼을 보내고, 성공하면 새 댓글 한 줄만 목록 끝에 붙인다. 실패하면 폼 밑에 메시지. */
async function submitComment(event) {
  event.preventDefault();
  const form = event.target;
  const button = form.querySelector("button");
  button.disabled = true;
  try {
    const c = await postJson(`/api/posts/${postId}/comments`, {
      author: form.elements.author.value,
      body: form.elements.body.value,
    });
    $("comments").append(commentItem(c));
    updateCount();
    form.elements.body.value = "";
    showMessage($("comment-message"), "");
  } catch (e) {
    showMessage($("comment-message"), e.message);
  } finally {
    button.disabled = false;
  }
}

$("comment-form").addEventListener("submit", submitComment);
$("summary-btn").addEventListener("click", () => {
  const postId = Number(location.pathname.split("/").pop());
  runAgent($("summary"), $("summary-btn"), { request: "이 게시글의 댓글 흐름을 정리해줘", type: "summary", post_id: postId });
});
loadPost();
