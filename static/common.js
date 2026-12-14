// 모든 화면이 같이 쓰는 도우미: API 호출, 요소 만들기, 날짜 표시, 메시지 칸.

/** API를 부르고 JSON을 돌려준다. 실패하면 서버의 error 메시지를 담은 Error를 던진다 (Q4). */
async function api(path, options = {}) {
  let res;
  try {
    res = await fetch(path, options);
  } catch {
    throw new Error("서버에 연결할 수 없습니다");
  }
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new Error(data?.error ?? `오류 ${res.status}`);
  return data;
}

/** 객체를 JSON으로 POST하고 응답 JSON을 돌려준다. */
function postJson(path, payload) {
  return api(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

/** 요소를 만들고 글자는 textContent로만 넣는다. 남이 쓴 글을 HTML로 해석하지 않기 위해 (XSS). */
function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (className) node.className = className;
  return node;
}

/** '2026-12-14T14:03:26'을 '2026-12-14 14:03'으로 바꾼다. 저장값이 이미 서울 시각이라 계산은 없다 (Q12). */
function formatDate(iso) {
  return iso.slice(0, 16).replace("T", " ");
}

/** 태그 배열을 태그 묶음 요소로 만든다. */
function tagList(tags) {
  const box = el("span", null, "tags");
  for (const t of tags) box.append(el("span", t, "tag"));
  return box;
}

/** 메시지 칸에 글을 쓴다. 빈 글이면 칸을 숨긴다. kind는 error 또는 info. */
function showMessage(node, text, kind = "error") {
  node.textContent = text;
  node.className = `message ${kind}`;
  node.hidden = !text;
}

/** 아직 연결 안 된 AI 버튼을 눌렀을 때, 어느 단계에서 연결되는지 알린다. */
function notReady(node, stage) {
  showMessage(node, `아직 연결되지 않았습니다 (${stage} 단계에서 연결)`, "info");
}
