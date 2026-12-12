// 상태
let currentPostId = null;
let allPosts = [];
let currentPage = 1;
const POSTS_PER_PAGE = 6;

// 섹션 & 네비게이션 요소
const sections = {
  list: document.getElementById("list-section"),
  detail: document.getElementById("detail-section"),
  write: document.getElementById("write-section"),
  ai: document.getElementById("ai-section"),
};

const navButtons = {
  list: document.getElementById("nav-list"),
  write: document.getElementById("nav-write"),
  ai: document.getElementById("nav-ai"),
};

// 목록 요소
const postCountEl = document.getElementById("post-count");
const postListEl = document.getElementById("post-list");
const paginationEl = document.getElementById("pagination");

// 상세 요소
const backToListBtn = document.getElementById("back-to-list");
const detailTitleEl = document.getElementById("detail-title");
const detailAuthorEl = document.getElementById("detail-author");
const detailDateEl = document.getElementById("detail-date");
const detailTagsEl = document.getElementById("detail-tags");
const detailBodyEl = document.getElementById("detail-body");
const aiSummarizeBtn = document.getElementById("ai-summarize-btn");
const aiSummaryResultEl = document.getElementById("ai-summary-result");

// 댓글 요소
const commentCountEl = document.getElementById("comment-count");
const commentListEl = document.getElementById("comment-list");
const commentFormEl = document.getElementById("comment-form");
const commentAuthorInput = document.getElementById("comment-author");
const commentBodyInput = document.getElementById("comment-body");

// 글쓰기 요소
const postFormEl = document.getElementById("post-form");
const postTitleInput = document.getElementById("post-title");
const postAuthorInput = document.getElementById("post-author");
const postTagsInput = document.getElementById("post-tags");
const postBodyInput = document.getElementById("post-body");
const aiCheckBtn = document.getElementById("ai-check-btn");
const aiCheckResultEl = document.getElementById("ai-check-result");

// AI 도우미 요소
const aiFormEl = document.getElementById("ai-form");
const aiQuestionInput = document.getElementById("ai-question");
const aiAnswerBoxEl = document.getElementById("ai-answer-box");
const aiAnswerEl = document.getElementById("ai-answer");
const aiSourcesEl = document.getElementById("ai-sources");

// 화면 전환
function showSection(name) {
  Object.entries(sections).forEach(([key, section]) => {
    section.classList.toggle("hidden", key !== name);
  });

  Object.entries(navButtons).forEach(([key, btn]) => {
    const isActive = key === name || (name === "detail" && key === "list");
    btn.classList.toggle("active", isActive);
  });
}

// ISO 날짜 문자열을 보기 좋게 변환 (예: 2026-12-12 14:15)
function formatDate(isoString) {
  if (!isoString) return "";
  return isoString.replace("T", " ").slice(0, 16);
}

// 태그 뱃지 생성
function createTagBadge(tagText) {
  const span = document.createElement("span");
  span.className = "tag";
  span.textContent = `#${tagText}`;
  return span;
}

// 1. 게시글 목록 불러오기 (GET /api/posts)
async function loadPosts(resetPage = false) {
  try {
    const res = await fetch("/api/posts");
    if (!res.ok) throw new Error("게시글 목록을 불러오지 못했습니다.");

    allPosts = await res.json();
    const totalPages = Math.max(1, Math.ceil(allPosts.length / POSTS_PER_PAGE));

    if (resetPage) {
      currentPage = 1;
    } else if (currentPage > totalPages) {
      currentPage = totalPages;
    }

    renderPostPage();
  } catch (err) {
    postListEl.innerHTML = `<li class="empty-state">${err.message}</li>`;
    paginationEl.innerHTML = "";
  }
}

// 현재 페이지 게시글 렌더링
function renderPostPage() {
  const totalPages = Math.max(1, Math.ceil(allPosts.length / POSTS_PER_PAGE));
  postCountEl.textContent = `총 ${allPosts.length}개 · ${currentPage} / ${totalPages} 페이지`;
  postListEl.innerHTML = "";

  if (allPosts.length === 0) {
    const empty = document.createElement("li");
    empty.className = "empty-state";
    empty.textContent = "아직 작성된 게시글이 없습니다. 첫 글을 남겨보세요!";
    postListEl.appendChild(empty);
    paginationEl.innerHTML = "";
    return;
  }

  const start = (currentPage - 1) * POSTS_PER_PAGE;
  const pagePosts = allPosts.slice(start, start + POSTS_PER_PAGE);

  pagePosts.forEach((post) => {
    const li = document.createElement("li");
    li.className = "post-item";
    li.addEventListener("click", () => openPostDetail(post.id));

    const title = document.createElement("div");
    title.className = "post-item-title";
    title.textContent = post.title;

    const meta = document.createElement("div");
    meta.className = "meta";
    const authorSpan = document.createElement("span");
    authorSpan.textContent = `작성자: ${post.author}`;
    const dateSpan = document.createElement("span");
    dateSpan.textContent = formatDate(post.created_at);
    meta.append(authorSpan, dateSpan);

    const tagsWrap = document.createElement("div");
    tagsWrap.className = "tags";
    (post.tags || []).forEach((tag) => {
      tagsWrap.appendChild(createTagBadge(tag));
    });

    const footer = document.createElement("div");
    footer.className = "post-item-footer";
    footer.append(meta, tagsWrap);

    li.append(title, footer);
    postListEl.appendChild(li);
  });

  renderPagination(totalPages);
}

// 페이지네이션 버튼 렌더링
function renderPagination(totalPages) {
  paginationEl.innerHTML = "";
  if (totalPages <= 1) return;

  const prevBtn = document.createElement("button");
  prevBtn.type = "button";
  prevBtn.className = "page-btn";
  prevBtn.textContent = "이전";
  prevBtn.disabled = currentPage === 1;
  prevBtn.addEventListener("click", () => goToPage(currentPage - 1));
  paginationEl.appendChild(prevBtn);

  for (let page = 1; page <= totalPages; page += 1) {
    const pageBtn = document.createElement("button");
    pageBtn.type = "button";
    pageBtn.className = "page-btn";
    if (page === currentPage) pageBtn.classList.add("active");
    pageBtn.textContent = String(page);
    pageBtn.addEventListener("click", () => goToPage(page));
    paginationEl.appendChild(pageBtn);
  }

  const nextBtn = document.createElement("button");
  nextBtn.type = "button";
  nextBtn.className = "page-btn";
  nextBtn.textContent = "다음";
  nextBtn.disabled = currentPage === totalPages;
  nextBtn.addEventListener("click", () => goToPage(currentPage + 1));
  paginationEl.appendChild(nextBtn);
}

function goToPage(page) {
  currentPage = page;
  renderPostPage();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

// 2. 게시글 상세 불러오기 (GET /api/posts/:id)
async function openPostDetail(postId) {
  try {
    const res = await fetch(`/api/posts/${postId}`);
    if (!res.ok) throw new Error("게시글을 찾을 수 없습니다.");

    const post = await res.json();
    currentPostId = post.id;

    detailTitleEl.textContent = post.title;
    detailAuthorEl.textContent = `작성자: ${post.author}`;
    detailDateEl.textContent = formatDate(post.created_at);
    detailBodyEl.textContent = post.body;

    detailTagsEl.innerHTML = "";
    (post.tags || []).forEach((tag) => {
      detailTagsEl.appendChild(createTagBadge(tag));
    });

    // AI 요약 영역 초기화
    aiSummaryResultEl.classList.add("hidden");
    aiSummaryResultEl.textContent = "";

    // 댓글 렌더링
    const comments = post.comments || [];
    commentCountEl.textContent = String(comments.length);
    commentListEl.innerHTML = "";

    if (comments.length === 0) {
      const empty = document.createElement("li");
      empty.className = "empty-state";
      empty.textContent = "아직 댓글이 없습니다. 첫 댓글을 남겨보세요!";
      commentListEl.appendChild(empty);
    } else {
      comments.forEach((comment) => {
        const li = document.createElement("li");
        li.className = "comment-item";

        const header = document.createElement("div");
        header.className = "comment-header";

        const author = document.createElement("span");
        author.className = "comment-author";
        author.textContent = comment.author;

        const date = document.createElement("span");
        date.textContent = formatDate(comment.created_at);

        header.append(author, date);

        const body = document.createElement("p");
        body.className = "comment-body";
        body.textContent = comment.body;

        li.append(header, body);
        commentListEl.appendChild(li);
      });
    }

    showSection("detail");
    window.scrollTo({ top: 0, behavior: "smooth" });
  } catch (err) {
    alert(err.message);
  }
}

// 3. 게시글 작성 (POST /api/posts)
postFormEl.addEventListener("submit", async (e) => {
  e.preventDefault();

  const title = postTitleInput.value.trim();
  const author = postAuthorInput.value.trim() || "익명";
  const body = postBodyInput.value.trim();
  const tags = postTagsInput.value
    .split(",")
    .map((tag) => tag.trim())
    .filter(Boolean);

  if (!title || !body) {
    alert("제목과 본문을 입력해 주세요.");
    return;
  }

  try {
    const res = await fetch("/api/posts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title, author, body, tags }),
    });

    const data = await res.json();
    if (!res.ok) {
      alert(data.error || "게시글 저장에 실패했습니다.");
      return;
    }

    postFormEl.reset();
    aiCheckResultEl.classList.add("hidden");
    aiCheckResultEl.textContent = "";

    await loadPosts(true);
    await openPostDetail(data.id);
  } catch (err) {
    alert("서버와 통신 중 오류가 발생했습니다.");
  }
});

// 4. 댓글 작성 (POST /api/posts/:id/comments)
commentFormEl.addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!currentPostId) return;

  const author = commentAuthorInput.value.trim();
  const body = commentBodyInput.value.trim();

  if (!author || !body) {
    alert("작성자와 댓글 내용을 모두 입력해 주세요.");
    return;
  }

  try {
    const res = await fetch(`/api/posts/${currentPostId}/comments`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ author, body }),
    });

    const data = await res.json();
    if (!res.ok) {
      alert(data.error || "댓글 등록에 실패했습니다.");
      return;
    }

    commentBodyInput.value = "";
    await openPostDetail(currentPostId);
  } catch (err) {
    alert("댓글 등록 중 오류가 발생했습니다.");
  }
});

// 네비게이션 버튼 이벤트
document.querySelector(".header h1").addEventListener("click", () => {
  showSection("list");
  loadPosts(true);
});

navButtons.list.addEventListener("click", () => {
  showSection("list");
  loadPosts(true);
});

navButtons.write.addEventListener("click", () => {
  showSection("write");
});

navButtons.ai.addEventListener("click", () => {
  showSection("ai");
});

backToListBtn.addEventListener("click", () => {
  showSection("list");
  loadPosts();
});

// --- 추후 Day 2~5에 연결할 AI 기능 버튼 안내 ---
aiSummarizeBtn.addEventListener("click", () => {
  aiSummaryResultEl.classList.remove("hidden");
  aiSummaryResultEl.textContent = "AI 요약 기능은 Day 5 Agent (/api/agent/run) 구현 후 연결될 예정입니다.";
});

aiCheckBtn.addEventListener("click", () => {
  aiCheckResultEl.classList.remove("hidden");
  aiCheckResultEl.textContent = "AI로 점검 기능은 Day 5 Agent (/api/agent/run) 구현 후 연결될 예정입니다.";
});

aiFormEl.addEventListener("submit", (e) => {
  e.preventDefault();
  aiAnswerBoxEl.classList.remove("hidden");
  aiAnswerEl.textContent = "AI 도우미(RAG) 기능은 Day 2~3 (/api/rag/ask) 구현 후 연결될 예정입니다.";
  aiSourcesEl.innerHTML = "";
});

// 초기 로드
loadPosts();
