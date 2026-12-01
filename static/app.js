const $ = id => document.getElementById(id);
function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, char => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[char]));
}
$("searchBtn").addEventListener("click", async () => {
  const button = $("searchBtn"), results = $("results");
  button.disabled = true; button.textContent = "Searching…";
  results.innerHTML = '<div class="empty">Searching public source references…</div>';
  try {
    const params = new URLSearchParams({show:$("show").value,q:$("query").value});
    const response = await fetch("/api/search?" + params);
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Search failed");
    results.innerHTML = data.results.length ? data.results.map(item => `
      <article class="result"><img src="${escapeHtml(item.thumbnail)}" alt="">
        <div><strong>${escapeHtml(item.title)}</strong><small>${escapeHtml(item.channel)}</small>
        <a href="${escapeHtml(item.url)}" target="_blank" rel="noopener">Open source ↗</a></div>
      </article>`).join("") : '<div class="empty">No results. Try another search.</div>';
  } catch (error) {
    results.innerHTML = '<div class="empty">' + escapeHtml(error.message) + '</div>';
  } finally {
    button.disabled = false; button.textContent = "Search sources";
  }
});
$("pageName").addEventListener("input", () => {
  $("watermarkPreview").textContent = $("pageName").value || "Top Clips";
});
$("renderBtn").addEventListener("click", async () => {
  const file = $("videoFile").files[0], status = $("renderStatus"), button = $("renderBtn");
  if (!file) { status.textContent = "Choose a video file first."; return; }
  if (!$("rights").checked) { status.textContent = "Confirm you have the rights or permission to use this footage."; return; }
  const form = new FormData();
  form.append("file", file);
  form.append("page_name", $("pageName").value || "Top Clips");
  form.append("confirm_rights", "yes");
  button.disabled = true; button.textContent = "Rendering…";
  status.textContent = "Rendering your vertical video. Keep this page open.";
  try {
    const response = await fetch("/api/render", {method:"POST",body:form});
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Render failed");
    status.innerHTML = 'Finished. <a href="' + escapeHtml(data.download_url) + '" style="color:#a3e635">Download your MP4</a>';
  } catch (error) {
    status.textContent = error.message;
  } finally {
    button.disabled = false; button.textContent = "Render video";
  }
});