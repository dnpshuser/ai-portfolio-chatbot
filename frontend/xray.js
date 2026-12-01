export function escapeHtml(str) {
  return str
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

function formatInlineMarkdown(escapedLine) {
  return escapedLine
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[^*])\*([^*]+?)\*(?!\*)/g, "$1<em>$2</em>")
    .replace(
      /\[([a-zA-Z0-9_-]+)\]/g,
      '<span class="cite-badge" title="Verified Source Document">[$1]</span>'
    );
}

export function renderAnswerWithCitations(rawText) {
  const escaped = escapeHtml(rawText);

  // Extract fenced code blocks first so list/heading parsers leave code untouched
  const codeBlocks = [];
  const withPlaceholders = escaped.replace(
    /```([a-zA-Z0-9_-]*)\n([\s\S]*?)```/g,
    (_, _lang, code) => {
      const idx = codeBlocks.length;
      codeBlocks.push(`<pre><code>${code.trimEnd()}</code></pre>`);
      return `\n@@CODE_BLOCK_${idx}@@\n`;
    }
  );

  const lines = withPlaceholders.split("\n");
  const htmlParts = [];
  let listType = null;

  const closeList = () => {
    if (listType) {
      htmlParts.push(`</${listType}>`);
      listType = null;
    }
  };

  for (const rawLine of lines) {
    const line = rawLine.trim();

    if (!line) {
      closeList();
      continue;
    }

    const codeMatch = line.match(/^@@CODE_BLOCK_(\d+)@@$/);
    if (codeMatch) {
      closeList();
      htmlParts.push(codeBlocks[Number(codeMatch[1])]);
      continue;
    }

    if (line.startsWith("### ")) {
      closeList();
      htmlParts.push(`<h3>${formatInlineMarkdown(line.slice(4))}</h3>`);
      continue;
    }

    if (line.startsWith("## ")) {
      closeList();
      htmlParts.push(`<h2>${formatInlineMarkdown(line.slice(3))}</h2>`);
      continue;
    }

    const ulMatch = line.match(/^[-*]\s+(.*)$/);
    if (ulMatch) {
      if (listType !== "ul") {
        closeList();
        listType = "ul";
        htmlParts.push("<ul>");
      }
      htmlParts.push(`<li>${formatInlineMarkdown(ulMatch[1])}</li>`);
      continue;
    }

    const olMatch = line.match(/^\d+\.\s+(.*)$/);
    if (olMatch) {
      if (listType !== "ol") {
        closeList();
        listType = "ol";
        htmlParts.push("<ol>");
      }
      htmlParts.push(`<li>${formatInlineMarkdown(olMatch[1])}</li>`);
      continue;
    }

    closeList();
    htmlParts.push(`<p>${formatInlineMarkdown(line)}</p>`);
  }

  closeList();
  return htmlParts.join("");
}

export function buildXRayDrawer(trace, doneMetrics = null) {
  const details = document.createElement("details");
  details.className = "xray-drawer";

  const cacheLabel = trace.cache_hit
    ? `CACHE HIT (sim=${trace.cache_sim})`
    : `CACHE MISS (sim=${trace.cache_sim})`;

  const timingParts = [
    `Rewrite: ${trace.rewrite_ms}ms`,
    `Cache: ${trace.cache_ms}ms`,
    `Hybrid RRF: ${trace.retrieval_ms}ms`,
    `Rerank: ${trace.rerank_ms}ms`,
  ];
  if (doneMetrics) {
    timingParts.push(`TTFT: ${doneMetrics.ttft_ms}ms`, `Total: ${doneMetrics.total_ms}ms`);
  }

  const sourcesHtml = trace.sources.length
    ? trace.sources
        .map(
          (s) =>
            `<div class="xray-source-item">• [${escapeHtml(s.doc_id)}] ${escapeHtml(
              s.section_heading
            )} (rerank=${s.rerank_score}/10)</div>`
        )
        .join("")
    : `<div class="xray-source-item">• None passed confidence threshold (>=5/10)</div>`;

  details.innerHTML = `
    <summary>Inspect RAG Pipeline — ${cacheLabel}</summary>
    <div class="xray-grid">
      <div><strong>Standalone Query:</strong> ${escapeHtml(trace.standalone_query)}</div>
      <div class="xray-metrics">${timingParts.join(" | ")}</div>
      <div><strong>Retrieved Parent Sections:</strong>${sourcesHtml}</div>
    </div>
  `;
  return details;
}