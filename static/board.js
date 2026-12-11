const byId = (id) => document.getElementById(id);
const postPath = (id) => "/posts/" + Number(id);
const postId = document.body.dataset.id;

function node(tag, text, className) {
  const element = document.createElement(tag);
  if (text != null) element.textContent = text;
  if (className) element.className = className;
  return element;
}

function postLink(post) {
  const link = node("a", post.title);
  link.href = postPath(post.id);
  return link;
}

function tagNodes(tags) {
  return tags.map((tag) => node("span", tag, "tag"));
}

function dateLabel(stamp) {
  return new Date(stamp).toLocaleString("ko-KR", { dateStyle: "medium", timeStyle: "short" });
}

async function api(path, data) {
  const options = data === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  };
  const response = await fetch(path, options);
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.error || "요청을 처리하지 못했어요.");
  return body;
}

function status(message, error = false) {
  const target = byId("status");
  target.textContent = message;
  target.hidden = !message;
  target.dataset.error = String(error);
}

async function action(button, task) {
  if (button) button.disabled = true;
  status("처리 중이에요…");
  try {
    await task();
    status("");
  } catch (error) {
    status(error.message, true);
  } finally {
    if (button) button.disabled = false;
  }
}

function showResult(result, writeForm = null) {
  const container = byId("result");
  container.replaceChildren(node("h2", "AI 답변"), node("p", result.answer, "preserve"));
  if (result.suggestion) {
    const { title, tags } = result.suggestion;
    container.append(node("p", "추천 제목 · " + title), node("p", "추천 태그 · " + tags.join(", ")));
    if (writeForm) {
      const apply = node("button", "추천 제목과 태그 적용");
      apply.type = "button";
      apply.addEventListener("click", () => {
        writeForm.elements.title.value = title;
        writeForm.elements.tags.value = tags.join(", ");
      });
      container.append(apply);
    }
  }
  if (result.sources?.length) {
    const list = node("ul");
    for (const source of result.sources) {
      const row = node("li", "#" + source.id + " ");
      row.append(postLink(source));
      list.append(row);
    }
    container.append(node("h3", "참고 게시글"), list);
  }
  if (result.tools?.length) {
    container.append(node("p", "사용한 도구 · " + result.tools.join(", "), "muted"));
  }
  container.hidden = false;
}

async function loadList() {
  const posts = await api("/api/posts");
  const entries = posts.map((post) => {
    const article = node("article", null, "panel stack");
    const heading = node("h2");
    heading.append(postLink(post));
    const tags = node("div", null, "tags");
    tags.append(...tagNodes(post.tags));
    article.append(heading, node("div", post.author + " · " + dateLabel(post.created_at), "muted"), tags);
    return article;
  });
  byId("posts").replaceChildren(...entries);
}

async function loadDetail() {
  const post = await api("/api/posts/" + postId);
  byId("title").textContent = post.title;
  byId("meta").textContent = post.author + " · " + dateLabel(post.created_at);
  byId("body").textContent = post.body;
  byId("tags").replaceChildren(...tagNodes(post.tags));
  const comments = post.comments.map((comment) => {
    const row = node("article", null, "comment");
    row.append(node("div", comment.author + " · " + dateLabel(comment.created_at), "muted"),
               node("p", comment.body, "preserve"));
    return row;
  });
  byId("comments").replaceChildren(...(comments.length ? comments : [node("p", "아직 댓글이 없어요.")]));
}

const view = document.body.dataset.view;
if (view === "list") action(null, loadList);
if (view === "detail") {
  const form = byId("comment-form");
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    action(event.submitter, async () => {
      const data = new FormData(form);
      await api("/api/posts/" + postId + "/comments", {
        author: data.get("author").trim() || "익명", body: data.get("body"),
      });
      form.reset();
      await loadDetail();
    });
  });
  const button = byId("summarize");
  button.addEventListener("click", () => action(button, async () => {
    const result = await api("/api/posts/" + postId + "/summary", {});
    byId("summary").textContent = result.summary;
    byId("summary").hidden = false;
  }));
  action(null, loadDetail);
}
if (view === "write") {
  const form = byId("write-form");
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    action(event.submitter, async () => {
      const data = new FormData(form);
      const post = await api("/api/posts", {
        title: data.get("title"), body: data.get("body"), author: data.get("author").trim() || "익명",
        tags: data.get("tags").split(",").map((tag) => tag.trim()).filter(Boolean),
      });
      window.location.href = postPath(post.id);
    });
  });
  const button = byId("review");
  button.addEventListener("click", () => action(button, async () => {
    const data = new FormData(form);
    const result = await api("/api/agent/run", {
      mode: "draft_check", title: data.get("title"), body: data.get("body"),
    });
    showResult(result, form);
  }));
}
if (view === "assistant") {
  const form = byId("ask-form");
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    action(event.submitter, async () => {
      const data = new FormData(form);
      const question = data.get("question");
      const result = data.get("mode") === "agent"
        ? await api("/api/agent/run", { request: question })
        : await api("/api/rag/ask", { question });
      showResult(result);
    });
  });
}
