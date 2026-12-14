// 글쓰기 화면: 폼을 저장하고 새 글 상세로 간다. "AI로 점검"은 ⑤ Agent에서 연결한다.

/** "TCP, 네트워크 ," 같은 입력을 ["TCP", "네트워크"]로 바꾼다. 개수 · 중복 검사는 서버가 한다 (Q7). */
function parseTags(text) {
  return text.split(",").map((t) => t.trim()).filter(Boolean);
}

/** 글을 저장하고, 성공하면 새 글 상세 화면으로 간다. 실패하면 서버 메시지를 폼 밑에 보여 준다. */
async function submitPost(event) {
  event.preventDefault();
  const f = event.target.elements;
  const button = event.target.querySelector("button[type=submit]");
  button.disabled = true;
  try {
    const post = await postJson("/api/posts", {
      title: f.title.value,
      body: f.body.value,
      tags: parseTags(f.tags.value),
      author: f.author.value,
    });
    location.href = `/posts/${post.id}`;
  } catch (e) {
    showMessage(document.getElementById("message"), e.message);
    button.disabled = false;
  }
}

document.getElementById("write-form").addEventListener("submit", submitPost);
document.getElementById("check-btn").addEventListener("click", () => notReady(document.getElementById("check"), "⑤ Agent"));
