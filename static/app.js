const elements = {
  scatter: document.querySelector("#scatter-chart"),
  tooltip: document.querySelector("#chart-tooltip"),
  curve: document.querySelector("#learning-curve"),
  learningRate: document.querySelector("#learning-rate"),
  learningRateValue: document.querySelector("#learning-rate-value"),
  updates: document.querySelector("#update-count"),
  updatesValue: document.querySelector("#update-count-value"),
  dropTypo: document.querySelector("#drop-typo"),
  playButton: document.querySelector("#play-button"),
  playLabel: document.querySelector("#play-label"),
  playIcon: document.querySelector("#play-icon"),
  stepButton: document.querySelector("#step-button"),
  resetButton: document.querySelector("#reset-button"),
  areaInput: document.querySelector("#area-input"),
  estimatePrice: document.querySelector("#estimate-price"),
  trainMse: document.querySelector("#train-mse"),
  testMse: document.querySelector("#test-mse"),
  testR2: document.querySelector("#test-r2"),
  parameters: document.querySelector("#parameters"),
  stepPill: document.querySelector("#step-pill"),
  datasetStatus: document.querySelector("#dataset-status"),
  chartDataNote: document.querySelector("#chart-data-note"),
  footerSampleNote: document.querySelector("#footer-sample-note"),
  cleanNote: document.querySelector("#clean-note"),
  imputationNote: document.querySelector("#imputation-note"),
  outlierLegend: document.querySelector("#outlier-legend"),
  toast: document.querySelector("#toast"),
  fileModeNotice: document.querySelector("#file-mode-notice"),
};

const state = {
  data: null,
  step: 0,
  area: 98,
  playing: false,
  animationFrame: null,
  lastFrameTime: 0,
  frameAccumulator: 0,
  requestId: 0,
  debounceTimer: null,
  toastTimer: null,
};

const priceFormatter = new Intl.NumberFormat("zh-CN", {
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
});

function svgNumber(value) {
  return Number.isFinite(value) ? value.toFixed(2) : "0";
}

function clamp(value, minimum, maximum) {
  return Math.min(maximum, Math.max(minimum, value));
}

function niceStep(span, targetTicks = 5) {
  if (!Number.isFinite(span) || span <= 0) return 1;
  const rough = span / targetTicks;
  const exponent = Math.floor(Math.log10(rough));
  const magnitude = 10 ** exponent;
  const fraction = rough / magnitude;
  let niceFraction = 1;
  if (fraction >= 7.5) niceFraction = 10;
  else if (fraction >= 3.5) niceFraction = 5;
  else if (fraction >= 1.5) niceFraction = 2;
  return niceFraction * magnitude;
}

function buildTicks(minimum, maximum, targetTicks = 5) {
  const step = niceStep(maximum - minimum, targetTicks);
  const start = Math.ceil(minimum / step) * step;
  const ticks = [];
  for (let value = start; value <= maximum + step * 0.001; value += step) {
    ticks.push(Number(value.toFixed(8)));
  }
  return ticks;
}

function currentModel() {
  if (!state.data?.history?.length) return null;
  return state.data.history[clamp(state.step, 0, state.data.history.length - 1)];
}

function predictPrice(area, model = currentModel()) {
  if (!state.data || !model || !Number.isFinite(area)) return null;
  const scaledArea = (area - state.data.dataset.mean_area) / state.data.dataset.std_area;
  return 100 * (model.w * scaledArea + model.b);
}

function selectedArea() {
  const value = Number(elements.areaInput.value);
  return Number.isFinite(value) && value > 0 ? value : state.area;
}

function datasetRows() {
  return state.data?.dataset?.rows ?? [];
}

function visibleRows() {
  return datasetRows().filter((row) => !row.excluded);
}

function chartDomain() {
  if (!state.data) return { xMin: 0, xMax: 170, yMin: 0, yMax: 400 };
  const baseXMax = state.data.dataset.x_domain[1];
  const area = selectedArea();
  const xMax = Math.max(baseXMax, Math.ceil((area + 10) / 10) * 10);
  const model = currentModel();
  const linePrices = model
    ? [predictPrice(0, model), predictPrice(xMax, model)]
    : [0, 0];
  const selectedPrice = predictPrice(area, model);
  const visiblePrices = visibleRows().map((row) => row.price);
  const yCandidate = Math.max(
    state.data.dataset.y_domain[1],
    ...linePrices,
    selectedPrice ?? 0,
    ...visiblePrices,
  );
  const yMax = Math.max(400, Math.ceil(yCandidate / 50) * 50);
  return { xMin: 0, xMax, yMin: 0, yMax };
}

function chartDimensions(container) {
  const width = Math.max(280, container.clientWidth || 800);
  const height = Math.max(300, container.clientHeight || 480);
  const compact = width < 560;
  return {
    width,
    height,
    compact,
    margin: {
      top: 18,
      right: compact ? 14 : 22,
      bottom: compact ? 54 : 62,
      left: compact ? 48 : 64,
    },
  };
}

function renderScatter() {
  if (!state.data) {
    elements.scatter.innerHTML =
      '<div class="chart-loading">正在加载训练数据...</div>';
    return;
  }

  const model = currentModel();
  const domain = chartDomain();
  const { width, height, compact, margin } = chartDimensions(elements.scatter);
  const plotWidth = width - margin.left - margin.right;
  const plotHeight = height - margin.top - margin.bottom;
  const xScale = (value) =>
    margin.left + ((value - domain.xMin) / (domain.xMax - domain.xMin)) * plotWidth;
  const yScale = (value) =>
    margin.top +
    plotHeight -
    ((value - domain.yMin) / (domain.yMax - domain.yMin)) * plotHeight;

  const xTicks = buildTicks(domain.xMin, domain.xMax, compact ? 4 : 5);
  const yTicks = buildTicks(domain.yMin, domain.yMax, compact ? 4 : 5);
  const area = selectedArea();
  const predictedPrice = predictPrice(area, model);
  const selectedX = clamp(xScale(area), margin.left, width - margin.right);

  let gridMarkup = "";
  for (const tick of yTicks) {
    const y = yScale(tick);
    gridMarkup += `<line class="chart-grid" x1="${margin.left}" y1="${svgNumber(
      y,
    )}" x2="${width - margin.right}" y2="${svgNumber(y)}" />`;
    gridMarkup += `<text class="chart-tick" x="${margin.left - 10}" y="${
      y + 4
    }" text-anchor="end">${Math.round(tick)}</text>`;
  }
  for (const tick of xTicks) {
    const x = xScale(tick);
    gridMarkup += `<line class="chart-grid" x1="${svgNumber(x)}" y1="${
      margin.top
    }" x2="${svgNumber(x)}" y2="${margin.top + plotHeight}" />`;
    gridMarkup += `<text class="chart-tick" x="${svgNumber(x)}" y="${
      margin.top + plotHeight + 20
    }" text-anchor="middle">${Math.round(tick)}</text>`;
  }

  const pointMarkup = visibleRows()
    .map((row) => {
      let status = row.split;
      let label = row.split === "test" ? "留出点" : "训练点";
      if (row.imputed) {
        status = "imputed";
        label = "中位数补齐";
      } else if (row.typo) {
        status = "outlier";
        label = "异常价格";
      }
      const cx = xScale(row.area);
      const cy = yScale(row.price);
      const radius = row.imputed ? 4.8 : 4.2;
      return `<circle class="point ${status}" cx="${svgNumber(cx)}" cy="${svgNumber(
        cy,
      )}" r="${radius}" data-row-id="${row.id}" tabindex="0" aria-label="${label}，面积 ${row.area.toFixed(
        1,
      )} 平方米，价格 ${row.price.toFixed(1)} 万元" />`;
    })
    .join("");

  let lineMarkup = "";
  if (model) {
    const yStart = clamp(yScale(predictPrice(domain.xMin, model)), margin.top - 2, height);
    const yEnd = clamp(yScale(predictPrice(domain.xMax, model)), margin.top - 2, height);
    lineMarkup = `<line class="regression-line" x1="${margin.left}" y1="${svgNumber(
      yStart,
    )}" x2="${width - margin.right}" y2="${svgNumber(yEnd)}" clip-path="url(#plotClip)" />`;
  }

  let guideMarkup = "";
  const nearestRow = visibleRows().reduce((nearest, row) => {
    if (!nearest) return row;
    return Math.abs(row.area - area) < Math.abs(nearest.area - area) ? row : nearest;
  }, null);
  if (predictedPrice !== null && Number.isFinite(predictedPrice)) {
    const predictedY = clamp(yScale(predictedPrice), margin.top, margin.top + plotHeight);
    const nearestY = nearestRow
      ? clamp(yScale(nearestRow.price), margin.top, margin.top + plotHeight)
      : margin.top + plotHeight;
    guideMarkup += `<line class="selection-guide" x1="${svgNumber(
      selectedX,
    )}" y1="${svgNumber(nearestY)}" x2="${svgNumber(selectedX)}" y2="${svgNumber(
      predictedY,
    )}" />`;
    guideMarkup += `<circle class="selection-dot" cx="${svgNumber(
      selectedX,
    )}" cy="${svgNumber(predictedY)}" r="4.6" />`;
    if (nearestRow && Math.abs(nearestRow.area - area) <= 2.5) {
      const nearestX = xScale(nearestRow.area);
      guideMarkup += `<circle cx="${svgNumber(nearestX)}" cy="${svgNumber(
        nearestY,
      )}" r="7.3" fill="none" stroke="#6956be" stroke-width="1.5" opacity=".85" />`;
    }
  }

  const xLabelY = height - 7;
  const yLabelX = 13;
  const yLabelY = margin.top + plotHeight / 2;
  elements.scatter.innerHTML = `
    <svg viewBox="0 0 ${width} ${height}" role="presentation">
      <defs>
        <clipPath id="plotClip">
          <rect x="${margin.left}" y="${margin.top}" width="${plotWidth}" height="${plotHeight}" />
        </clipPath>
      </defs>
      ${gridMarkup}
      <line class="chart-axis" x1="${margin.left}" y1="${margin.top + plotHeight}" x2="${
        width - margin.right
      }" y2="${margin.top + plotHeight}" />
      <line class="chart-axis" x1="${margin.left}" y1="${margin.top}" x2="${
        margin.left
      }" y2="${margin.top + plotHeight}" />
      ${lineMarkup}
      ${pointMarkup}
      ${guideMarkup}
      <text class="chart-axis-label" x="${margin.left + plotWidth / 2}" y="${xLabelY}" text-anchor="middle">面积 / m²</text>
      <text class="chart-axis-label" x="${yLabelX}" y="${yLabelY}" text-anchor="middle" transform="rotate(-90 ${yLabelX} ${yLabelY})">价格 / 万元</text>
    </svg>
  `;

  attachPointTooltips();
}

function attachPointTooltips() {
  elements.scatter.querySelectorAll(".point").forEach((point) => {
    const row = datasetRows().find((item) => item.id === Number(point.dataset.rowId));
    if (!row) return;

    const show = (event) => showPointTooltip(row, event);
    point.addEventListener("pointerenter", show);
    point.addEventListener("pointermove", show);
    point.addEventListener("pointerleave", hideTooltip);
    point.addEventListener("focus", show);
    point.addEventListener("blur", hideTooltip);
  });
}

function showPointTooltip(row, event) {
  let status = "训练样本";
  if (row.imputed) status = "面积由训练集中位数补齐";
  else if (row.typo) status = "录入异常，当前参与训练";
  else if (row.split === "test") status = "留出测试样本";

  elements.tooltip.innerHTML = `
    <div class="tooltip-title">${row.area.toFixed(1)} m² · ${row.price.toFixed(
      1,
    )} 万元</div>
    <div class="tooltip-muted">${status}</div>
  `;
  elements.tooltip.hidden = false;

  const parentRect = elements.tooltip.parentElement.getBoundingClientRect();
  let left = event.clientX - parentRect.left + 13;
  let top = event.clientY - parentRect.top + 13;
  const tooltipRect = elements.tooltip.getBoundingClientRect();
  if (left + tooltipRect.width > parentRect.width - 8) {
    left = event.clientX - parentRect.left - tooltipRect.width - 13;
  }
  if (top + tooltipRect.height > parentRect.height - 8) {
    top = event.clientY - parentRect.top - tooltipRect.height - 13;
  }
  elements.tooltip.style.left = `${Math.max(8, left)}px`;
  elements.tooltip.style.top = `${Math.max(8, top)}px`;
}

function hideTooltip() {
  elements.tooltip.hidden = true;
}

function renderLearningCurve() {
  if (!state.data) {
    elements.curve.innerHTML = "";
    return;
  }
  const width = Math.max(220, elements.curve.clientWidth || 320);
  const height = Math.max(90, elements.curve.clientHeight || 116);
  const margin = { top: 8, right: 8, bottom: 20, left: 9 };
  const plotWidth = width - margin.left - margin.right;
  const plotHeight = height - margin.top - margin.bottom;
  const values = state.data.history.map((item) => item.train_mse_scaled);
  const maxValue = Math.max(...values, 0.001);
  const xScale = (index) =>
    margin.left +
    (index / Math.max(1, state.data.history.length - 1)) * plotWidth;
  const yScale = (value) =>
    margin.top + plotHeight - (value / maxValue) * plotHeight;
  const path = values
    .map(
      (value, index) =>
        `${index === 0 ? "M" : "L"}${svgNumber(xScale(index))},${svgNumber(
          yScale(value),
        )}`,
    )
    .join(" ");
  const marker = state.data.history[clamp(state.step, 0, values.length - 1)];
  const markerIndex = state.step;

  let grid = "";
  for (let index = 1; index <= 3; index += 1) {
    const y = margin.top + (plotHeight / 4) * index;
    grid += `<line class="curve-grid" x1="${margin.left}" y1="${svgNumber(
      y,
    )}" x2="${width - margin.right}" y2="${svgNumber(y)}" />`;
  }

  elements.curve.innerHTML = `
    <svg viewBox="0 0 ${width} ${height}" role="presentation">
      ${grid}
      <path class="curve-line" d="${path}" />
      <circle class="curve-marker" cx="${svgNumber(
        xScale(markerIndex),
      )}" cy="${svgNumber(yScale(marker.train_mse_scaled))}" r="3.8" />
      <text class="curve-label" x="${margin.left}" y="${height - 3}">0</text>
      <text class="curve-label" x="${width - margin.right}" y="${
        height - 3
      }" text-anchor="end">${state.data.history.length - 1}</text>
    </svg>
  `;
}

function renderMetrics() {
  const model = currentModel();
  if (!model) {
    elements.trainMse.textContent = "--";
    elements.testMse.textContent = "--";
    elements.testR2.textContent = "--";
    elements.parameters.textContent = "--";
    elements.stepPill.textContent = "尚未训练";
    return;
  }

  elements.trainMse.textContent =
    model.train_mse_scaled < 0.001
      ? model.train_mse_scaled.toExponential(1)
      : model.train_mse_scaled.toFixed(3);
  elements.testMse.textContent = model.test_mse.toFixed(1);
  elements.testR2.textContent =
    model.test_r2 === null ? "--" : model.test_r2.toFixed(3);
  elements.parameters.textContent = `${model.w.toFixed(2)} / ${model.b.toFixed(2)}`;
  elements.stepPill.textContent = `第 ${state.step} 步`;
}

function renderPrediction() {
  const price = predictPrice(selectedArea());
  elements.estimatePrice.textContent =
    price === null ? "--" : `${priceFormatter.format(price)} 万元`;
}

function renderSlider(input, output) {
  const minimum = Number(input.min);
  const maximum = Number(input.max);
  const value = Number(input.value);
  const progress = ((value - minimum) / (maximum - minimum)) * 100;
  input.style.setProperty("--range-progress", `${progress}%`);
  if (output) {
    output.textContent = Number.isInteger(value) ? String(value) : value.toFixed(2);
  }
}

function renderDatasetMeta() {
  if (!state.data) return;
  const { counts, median_area } = state.data.dataset;
  elements.datasetStatus.textContent = `${counts.total} 条样本 · 数据已就绪`;
  elements.chartDataNote.textContent = `${counts.train} 训练 · ${
    counts.test
  } 测试 · 中位数 ${median_area.toFixed(1)} m²`;
  elements.footerSampleNote.textContent = `${counts.total} 条样本 · ${counts.train} 训练 / ${counts.test} 测试`;
  elements.cleanNote.textContent = state.data.settings.drop_typo
    ? "已排除 1 条录入错误"
    : "异常价格正在影响拟合";
  elements.imputationNote.textContent = `缺失面积使用训练集中位数 ${median_area.toFixed(
    1,
  )} m² 补齐。`;
  elements.outlierLegend.hidden = state.data.settings.drop_typo;
}

function renderPlaybackState() {
  if (state.playing) {
    elements.playButton.classList.add("is-playing");
    elements.playLabel.textContent = "暂停训练";
    elements.playIcon.setAttribute("d", "M6.5 4v12M13.5 4v12");
    elements.playButton.setAttribute("aria-pressed", "true");
  } else {
    elements.playButton.classList.remove("is-playing");
    elements.playLabel.textContent = "播放训练";
    elements.playIcon.setAttribute("d", "M6.5 4.3 15 10l-8.5 5.7V4.3Z");
    elements.playButton.setAttribute("aria-pressed", "false");
  }
}

function renderAll() {
  renderSlider(elements.learningRate, elements.learningRateValue);
  renderSlider(elements.updates, elements.updatesValue);
  renderDatasetMeta();
  renderMetrics();
  renderScatter();
  renderLearningCurve();
  renderPrediction();
  renderPlaybackState();
}

function showToast(message, isError = false) {
  window.clearTimeout(state.toastTimer);
  elements.toast.textContent = message;
  elements.toast.classList.toggle("error", isError);
  elements.toast.hidden = false;
  state.toastTimer = window.setTimeout(() => {
    elements.toast.hidden = true;
  }, 3600);
}

async function requestModel({ resetStep = true } = {}) {
  const requestId = ++state.requestId;
  elements.datasetStatus.textContent = "正在更新模型";
  try {
    const response = await fetch("/api/model", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        learning_rate: Number(elements.learningRate.value),
        updates: Number(elements.updates.value),
        drop_typo: elements.dropTypo.checked,
      }),
    });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || "模型计算失败");
    if (requestId !== state.requestId) return;
    state.data = payload;
    state.step = resetStep ? 0 : payload.history.length - 1;
    renderAll();
  } catch (error) {
    if (requestId !== state.requestId) return;
    showToast(error.message || "无法连接本地服务", true);
    elements.datasetStatus.textContent = "模型更新失败";
  }
}

function debounceRequestModel() {
  window.clearTimeout(state.debounceTimer);
  stopPlayback();
  state.debounceTimer = window.setTimeout(() => {
    requestModel({ resetStep: true });
  }, 150);
}

function stopPlayback() {
  state.playing = false;
  if (state.animationFrame !== null) {
    window.cancelAnimationFrame(state.animationFrame);
    state.animationFrame = null;
  }
  state.lastFrameTime = 0;
  state.frameAccumulator = 0;
  renderPlaybackState();
}

function playbackTick(timestamp) {
  if (!state.playing || !state.data) return;
  if (!state.lastFrameTime) state.lastFrameTime = timestamp;
  const delta = timestamp - state.lastFrameTime;
  state.lastFrameTime = timestamp;
  state.frameAccumulator += delta;
  const interval = 105;

  while (state.frameAccumulator >= interval && state.playing) {
    state.frameAccumulator -= interval;
    state.step += 1;
    if (state.step >= state.data.history.length - 1) {
      state.step = state.data.history.length - 1;
      stopPlayback();
    }
    renderMetrics();
    renderScatter();
    renderLearningCurve();
    renderPrediction();
  }

  if (state.playing) {
    state.animationFrame = window.requestAnimationFrame(playbackTick);
  }
}

function togglePlayback() {
  if (!state.data) return;
  if (state.playing) {
    stopPlayback();
    return;
  }
  if (state.step >= state.data.history.length - 1) {
    state.step = 0;
  }
  state.playing = true;
  state.lastFrameTime = 0;
  state.frameAccumulator = 0;
  renderMetrics();
  renderScatter();
  renderLearningCurve();
  renderPrediction();
  renderPlaybackState();
  state.animationFrame = window.requestAnimationFrame(playbackTick);
}

async function stepForward() {
  if (!state.data) return;
  stopPlayback();
  if (state.step < state.data.history.length - 1) {
    state.step += 1;
    renderMetrics();
    renderScatter();
    renderLearningCurve();
    renderPrediction();
    return;
  }

  const nextUpdates = Math.min(100, Number(elements.updates.value) + 1);
  if (nextUpdates === Number(elements.updates.value)) {
    showToast("训练次数已到当前上限 100");
    return;
  }
  elements.updates.value = String(nextUpdates);
  renderSlider(elements.updates, elements.updatesValue);
  await requestModel({ resetStep: false });
}

function resetTraining() {
  if (!state.data) return;
  stopPlayback();
  state.step = 0;
  renderMetrics();
  renderScatter();
  renderLearningCurve();
  renderPrediction();
}

function handleAreaInput() {
  const area = Number(elements.areaInput.value);
  if (Number.isFinite(area) && area > 0) {
    state.area = area;
  }
  renderScatter();
  renderPrediction();
}

async function bootstrap() {
  if (window.location.protocol === "file:") {
    elements.fileModeNotice.hidden = false;
    elements.datasetStatus.textContent = "需要启动 Python 服务";
    elements.scatter.innerHTML =
      '<div class="chart-loading">请运行 python app.py 后从本地服务打开页面</div>';
    return;
  }

  try {
    const response = await fetch("/api/bootstrap", { headers: { Accept: "application/json" } });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || "数据加载失败");
    state.data = payload;
    state.step = payload.history.length - 1;
    state.area = payload.recommended_area;
    elements.learningRate.value = String(payload.settings.learning_rate);
    elements.updates.value = String(payload.settings.updates);
    elements.dropTypo.checked = payload.settings.drop_typo;
    elements.areaInput.value = String(payload.recommended_area);
    renderAll();
  } catch (error) {
    elements.datasetStatus.textContent = "数据加载失败";
    showToast(error.message || "无法加载数据", true);
  }
}

elements.playButton.addEventListener("click", togglePlayback);
elements.stepButton.addEventListener("click", stepForward);
elements.resetButton.addEventListener("click", resetTraining);
elements.learningRate.addEventListener("input", () => {
  renderSlider(elements.learningRate, elements.learningRateValue);
  debounceRequestModel();
});
elements.updates.addEventListener("input", () => {
  renderSlider(elements.updates, elements.updatesValue);
  debounceRequestModel();
});
elements.dropTypo.addEventListener("change", debounceRequestModel);
elements.areaInput.addEventListener("input", handleAreaInput);
elements.areaInput.addEventListener("change", () => {
  const value = Number(elements.areaInput.value);
  const clamped = clamp(Number.isFinite(value) ? value : 98, 20, 300);
  elements.areaInput.value = String(clamped);
  state.area = clamped;
  renderScatter();
  renderPrediction();
});

let resizeTimer = null;
window.addEventListener("resize", () => {
  window.clearTimeout(resizeTimer);
  resizeTimer = window.setTimeout(() => {
    renderScatter();
    renderLearningCurve();
  }, 100);
});

renderSlider(elements.learningRate, elements.learningRateValue);
renderSlider(elements.updates, elements.updatesValue);
bootstrap();
