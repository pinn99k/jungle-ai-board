// 글쓰기 화면: 폼을 저장하고 새 글 상세로 간다. "AI로 점검"은 Agent(check)로 중복 · 제목 · 태그를 받는다 (통합 시나리오).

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
let suggestion = null;

/** 지금 쓴 제목 · 본문을 Agent(check)에 보내 중복 가능성 · 추천 제목 · 태그 · 참고 글을 받는다. */
async function checkDraft() {
  const f = document.getElementById("write-form").elements;
  const request = `제목: ${f.title.value}\n본문: ${f.body.value}`;
  const data = await runAgent(document.getElementById("check"), document.getElementById("check-btn"), { request, type: "check" });
  suggestion = data && data.result;
  document.getElementById("apply-btn").hidden = !suggestion;
}

/** 추천 제목과 태그를 폼에 채운다. 저장은 사용자가 직접 누른다 (시나리오 6). */
function applySuggestion() {
  const f = document.getElementById("write-form").elements;
  f.title.value = suggestion.title;
  f.tags.value = suggestion.tags.join(", ");
}

document.getElementById("check-btn").addEventListener("click", checkDraft);
document.getElementById("apply-btn").addEventListener("click", applySuggestion);
