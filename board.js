"use strict";

const board = document.querySelector("#board");
const assistant = document.querySelector("#assistant");
const assistantForm = document.querySelector("#assistant-form");
const assistantResult = document.querySelector("#assistant-result");
const time = new Intl.DateTimeFormat("ko-KR", { dateStyle: "medium", timeStyle: "short" });
let renderVersion = 0;

async function api(path, payload) {
  const response = await fetch(path, payload === undefined ? undefined : {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const result = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(result.error || "요청을 처리하지 못했습니다. (" + response.status + ")");
  }
  return result;
}

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function postLink(post) {
  const link = element("a", post.title);
  link.href = "#post/" + post.id;
  return link;
}

function showTags(container, tags) {
  container.replaceChildren(...tags.map((tag) => element("span", tag, "tag")));
}

function showMessage(container, message, isError = false) {
  container.hidden = false;
  container.replaceChildren(element("p", message, isError ? "error" : "muted"));
}

function showAnswer(container, result) {
  container.hidden = false;
  container.replaceChildren(element("p", result.answer, "answer"));
  if (result.title) {
    container.append(element("h3", "추천 제목"), element("p", result.title));
  }
  if (result.tags?.length) {
    container.append(element("h3", "추천 태그"));
    const tags = element("div", undefined, "tags");
    showTags(tags, result.tags);
    container.append(tags);
  }
  if (result.sources?.length) {
    const sourceList = element("ul");
    for (const post of result.sources) {
      const item = element("li");
      item.append(postLink({ id: post.id, title: "[" + post.id + "] " + post.title }));
      sourceList.append(item);
    }
    container.append(element("h3", "참고 게시글"), sourceList);
  }
  if (result.used_tools?.length) {
    container.append(element("p", "사용한 도구 · " + result.used_tools.join(" → "), "muted"));
  }
  if (result.run_id) {
    container.append(element("p", "실행 ID · " + result.run_id, "muted"));
  }
}

function template(id) {
  const fragment = document.querySelector("#" + id).content.cloneNode(true);
  board.replaceChildren(fragment);
}

function listView(posts) {
  template("list-view");
  const count = board.querySelector("[data-count]");
  const list = board.querySelector("[data-posts]");
  const filter = board.querySelector("#filter");

  function update() {
    const query = filter.value.trim().toLowerCase();
    const matches = posts.filter((post) =>
      [post.title, post.author, ...post.tags].some((value) => value.toLowerCase().includes(query))
    );
    count.textContent = matches.length + "개 게시글";
    list.replaceChildren();
    for (const post of matches) {
      const item = element("li", undefined, "post-row");
      const tags = element("div", undefined, "tags");
      showTags(tags, post.tags);
      item.append(postLink(post), element("p", post.author + " · " + time.format(new Date(post.created_at)), "muted"), tags);
      list.append(item);
    }
    if (!matches.length) list.append(element("li", "검색 결과가 없습니다.", "muted"));
  }
  filter.addEventListener("input", update);
  update();
}

function detailView(post) {
  template("detail-view");
  board.querySelector("[data-title]").textContent = post.title;
  board.querySelector("[data-meta]").textContent = post.author + " · " + time.format(new Date(post.created_at));
  board.querySelector("[data-body]").textContent = post.body;
  showTags(board.querySelector("[data-tags]"), post.tags);
  const list = board.querySelector("[data-comments]");
  const count = board.querySelector("[data-comment-count]");
  const form = board.querySelector("[data-comment-form]");
  const status = board.querySelector("[data-comment-status]");
  const summary = board.querySelector("[data-summary-result]");
  const summaryButton = board.querySelector("[data-summary]");

  function showComments() {
    count.textContent = "댓글 " + post.comments.length;
    list.replaceChildren();
    for (const comment of post.comments) {
      const item = element("li");
      item.append(element("p", comment.author + " · " + time.format(new Date(comment.created_at)), "muted"),
                  element("p", comment.body, "prose"));
      list.append(item);
    }
    if (!post.comments.length) list.append(element("li", "작성된 댓글이 없습니다.", "muted"));
  }
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = form.querySelector("button");
    button.disabled = true;
    status.textContent = "";
    try {
      const comment = await api("/api/posts/" + post.id + "/comments", {
        author: form.elements.author.value.trim() || "익명",
        body: form.elements.body.value,
      });
      post.comments.push(comment);
      form.elements.body.value = "";
      showComments();
      summary.hidden = true;
      status.classList.remove("error");
      status.textContent = "댓글을 등록했습니다.";
    } catch (error) {
      status.classList.add("error");
      status.textContent = error.message;
    } finally {
      button.disabled = false;
    }
  });
  summaryButton.addEventListener("click", async () => {
    summaryButton.disabled = true;
    showMessage(summary, "게시글과 댓글을 요약하는 중입니다…");
    try {
      showAnswer(summary, await api("/api/agent/run", {
        request: "댓글 흐름을 요약해줘", intent: "summary", post_id: post.id,
      }));
    } catch (error) {
      showMessage(summary, error.message, true);
    } finally {
      summaryButton.disabled = false;
    }
  });
  showComments();
}

function composeView() {
  template("compose-view");
  const form = board.querySelector("[data-compose]");
  const status = board.querySelector("[data-compose-status]");
  const result = board.querySelector("[data-review-result]");
  const review = board.querySelector("[data-review]");
  const save = form.querySelector('button[type="submit"]');

  review.addEventListener("click", async () => {
    if (!form.elements.body.value.trim()) {
      form.elements.body.setCustomValidity("점검할 본문을 입력해주세요.");
      form.elements.body.reportValidity();
      form.elements.body.setCustomValidity("");
      return;
    }
    const title = form.elements.title.value.trim();
    review.disabled = true;
    save.disabled = true;
    showMessage(result, "유사 게시글을 확인하는 중입니다…");
    try {
      const suggestion = await api("/api/agent/run", {
        request: "AI로 초안을 점검해줘", intent: "review", body: form.elements.body.value,
        ...(title ? { title } : {}),
      });
      showAnswer(result, suggestion);
      if (suggestion.title || suggestion.tags?.length) {
        const apply = element("button", "추천 제목·태그 적용", "secondary");
        apply.type = "button";
        apply.addEventListener("click", () => {
          if (suggestion.title) form.elements.title.value = suggestion.title;
          if (suggestion.tags?.length) form.elements.tags.value = suggestion.tags.join(", ");
          form.elements.title.focus();
        });
        result.append(apply);
      }
    } catch (error) {
      showMessage(result, error.message, true);
    } finally {
      review.disabled = false;
      save.disabled = false;
    }
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    save.disabled = true;
    review.disabled = true;
    status.textContent = "";
    try {
      const post = await api("/api/posts", {
        title: form.elements.title.value,
        body: form.elements.body.value,
        author: form.elements.author.value.trim() || "익명",
        tags: form.elements.tags.value.split(",").map((tag) => tag.trim()).filter(Boolean),
      });
      location.hash = "#post/" + post.id;
    } catch (error) {
      status.classList.add("error");
      status.textContent = error.message;
    } finally {
      save.disabled = false;
      review.disabled = false;
    }
  });
}

async function navigate() {
  const version = ++renderVersion;
  const route = location.hash;
  board.setAttribute("aria-busy", "true");
  try {
    if (route === "#new") {
      composeView();
      board.querySelector("[name=title]").focus();
    } else {
      const post = /^#post\/([0-9]+)$/.exec(route);
      if (post) {
        const detail = await api("/api/posts/" + post[1]);
        if (version === renderVersion) detailView(detail);
      } else {
        const posts = await api("/api/posts");
        if (version === renderVersion) listView(posts);
      }
    }
    if (route === "#assistant" && version === renderVersion) {
      assistant.scrollIntoView({ block: "nearest" });
      assistantForm.elements.question.focus();
    }
  } catch (error) {
    if (version === renderVersion) {
      const back = element("a", "← 목록으로", "back");
      back.href = "#posts";
      board.replaceChildren(back, element("p", error.message, "error"));
    }
  } finally {
    if (version === renderVersion) board.setAttribute("aria-busy", "false");
  }
}

assistantForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const askAgent = event.submitter?.value === "agent";
  const question = assistantForm.elements.question.value;
  const buttons = [...assistantForm.querySelectorAll("button")];
  buttons.forEach((button) => { button.disabled = true; });
  showMessage(assistantResult, "게시판에서 근거를 확인하는 중입니다…");
  try {
    const result = askAgent
      ? await api("/api/agent/run", { request: question })
      : await api("/api/rag/ask", { question });
    showAnswer(assistantResult, result);
  } catch (error) {
    showMessage(assistantResult, error.message, true);
  } finally {
    buttons.forEach((button) => { button.disabled = false; });
  }
});

document.querySelector("#assistant-link").addEventListener("click", (event) => {
  event.preventDefault();
  assistant.scrollIntoView({ block: "nearest" });
  assistantForm.elements.question.focus();
});
window.addEventListener("hashchange", navigate);
navigate();
