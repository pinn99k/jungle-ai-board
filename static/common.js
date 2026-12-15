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

const AGENT_LABELS = {
  answer: "답", duplicate: "중복 가능성", reason: "이유", title: "추천 제목", tags: "추천 태그",
  summary: "요약", points: "논점", topics: "많이 나온 주제",
};

/** Agent에 요청을 보내고 결과를 box에 그린다. 기다리는 동안 버튼을 잠근다. 성공하면 응답 데이터를 돌려준다. */
async function runAgent(box, button, payload) {
  button.disabled = true;
  box.hidden = false;
  box.replaceChildren(el("p", "Agent가 도구를 고르며 자료를 모으는 중... (10~30초)", "muted"));
  try {
    const data = await postJson("/api/agent/run", payload);
    renderAgent(box, data);
    return data;
  } catch (e) {
    box.replaceChildren(el("p", e.message, "message error"));
    return null;
  } finally {
    button.disabled = false;
  }
}

/** Agent 응답을 그린다: 유형 → 결과 칸들 → 참고 글 → 못 한 일 → 사용한 도구 목록(명세). 글자는 모두 textContent. */
function renderAgent(box, data) {
  const how = data.classified_by === "button" ? "버튼" : "AI 분류";
  box.replaceChildren(el("p", `유형: ${data.type_label} (${how}) · ${data.steps}바퀴 · ${(data.ms / 1000).toFixed(1)}초`, "muted"));
  for (const [key, value] of Object.entries(data.result)) {
    if (!(key in AGENT_LABELS) || value == null || value.length === 0) continue;
    const row = el("p");
    row.append(el("strong", `${AGENT_LABELS[key]}: `), Array.isArray(value) ? tagList(value) : value);
    box.append(row);
  }
  if (data.result.refs.length) box.append(agentRefs(data.result.refs));
  if (data.result.notes) box.append(el("p", `못 한 일: ${data.result.notes}`, "message info"));
  if (data.stopped) box.append(el("p", `한도에 닿아 멈춤: ${data.stopped}`, "message info"));
  box.append(el("strong", "사용한 도구"), agentTools(data.tools_used));
}

/** 참고 글 번호들을 상세 화면 링크 줄로 만든다. */
function agentRefs(refs) {
  const row = el("p");
  row.append(el("strong", "참고 글: "));
  for (const id of refs) {
    const link = el("a", `[${id}] `);
    link.href = `/posts/${id}`;
    row.append(link);
  }
  return row;
}

/** 사용한 도구 목록: ✓/✗, 이름(인자), 실패 이유. */
function agentTools(tools) {
  const list = el("ul", null, "muted");
  for (const t of tools) {
    list.append(el("li", `${t.ok ? "✓" : "✗"} ${t.name}(${JSON.stringify(t.args)})${t.error ? " → " + t.error : ""}`));
  }
  return list;
}
