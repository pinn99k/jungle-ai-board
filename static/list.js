// 목록 화면: 글 목록을 받아 표로 그린다.

/** 글 하나를 표의 한 줄로 만든다. 제목을 누르면 상세 화면으로 간다. */
function postRow(post) {
  const link = el("a", post.title);
  link.href = `/posts/${post.id}`;
  const title = el("td");
  title.append(link);
  const tags = el("td");
  tags.append(tagList(post.tags));
  const tr = el("tr");
  tr.append(el("td", post.id, "num"), title, el("td", post.author), tags, el("td", formatDate(post.created_at), "date"));
  return tr;
}

/** 목록을 불러와 그린다. 실패하면 메시지를 보여 준다. */
async function main() {
  const message = document.getElementById("message");
  try {
    const posts = await api("/api/posts");
    document.getElementById("rows").append(...posts.map(postRow));
    if (posts.length === 0) showMessage(message, "아직 글이 없습니다", "info");
  } catch (e) {
    showMessage(message, e.message);
  }
}

main();
