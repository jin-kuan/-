let currentRecordId = null;

const imageInput = document.querySelector("#imageInput");
const statusBox = document.querySelector("#status");
const resultBox = document.querySelector("#result");
const warningsBox = document.querySelector("#warnings");
const markedImage = document.querySelector("#markedImage");

document.querySelector("#countButton").addEventListener("click", () => upload("/count"));
document.querySelector("#detectButton").addEventListener("click", () => upload("/detect"));
document.querySelector("#recentButton").addEventListener("click", loadRecent);
document.querySelector("#feedbackForm").addEventListener("submit", submitFeedback);

loadModelStatus();

async function loadModelStatus() {
  const response = await fetch("/model_status");
  const data = await response.json();
  const detector = data.disc_detector.exists ? "計數模型已找到" : "使用 Hough 備援";
  const classifier = data.defect_classifier.exists ? "瑕疵模型已找到" : "瑕疵模型未載入";
  document.querySelector("#modelStatus").textContent = `模型版本：${data.model_version} / ${detector} / ${classifier}`;
}

async function upload(endpoint) {
  const file = imageInput.files[0];
  if (!file) {
    setStatus("請先選擇或拍攝圖片");
    return;
  }

  const formData = new FormData();
  formData.append("image", file);
  setStatus("處理中");
  resultBox.classList.add("hidden");

  try {
    const response = await fetch(endpoint, { method: "POST", body: formData });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(formatMessage(data.detail || data.error || "request_failed"));
    }
    renderResult(data);
    setStatus("完成");
  } catch (error) {
    setStatus(`失敗：${error.message}`);
  }
}

function renderResult(data) {
  currentRecordId = data.record_id;
  document.querySelector("#confirmedCount").textContent = data.confirmed_count;
  document.querySelector("#reviewCount").textContent = data.review_count;
  document.querySelector("#goodCount").textContent = data.good;
  document.querySelector("#badCount").textContent = data.bad;
  document.querySelector("#suspectCount").textContent = data.suspect;
  document.querySelector("#timeCost").textContent = `${data.processing_time_ms} 毫秒`;
  warningsBox.textContent = (data.warnings || []).map(formatMessage).join(" / ");
  markedImage.src = `${data.marked_url}?t=${Date.now()}`;
  resultBox.classList.remove("hidden");
}

async function submitFeedback(event) {
  event.preventDefault();
  if (!currentRecordId) {
    setStatus("沒有可回報的紀錄");
    return;
  }

  const payload = {
    record_id: currentRecordId,
    correct_count: document.querySelector("#correctCount").value,
    problem_type: document.querySelector("#problemType").value,
    note: document.querySelector("#feedbackNote").value,
  };
  const response = await fetch("/feedback", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await response.json();
  if (!response.ok) {
    setStatus(`回報失敗：${formatMessage(data.error)}`);
    return;
  }
  currentRecordId = data.record_id;
  setStatus("已保存問題紀錄");
}

async function loadRecent() {
  const panel = document.querySelector("#recentRecords");
  const response = await fetch("/records/recent?limit=10");
  const data = await response.json();
  panel.innerHTML = (data.records || []).map((record) => `
    <div class="record-item">
      <div>
        <strong>${record.confirmed_count}</strong>
        <span>待確認 ${record.review_count} / ${record.timestamp}</span>
      </div>
      <a href="${record.marked_url}" target="_blank" rel="noreferrer">標記圖</a>
    </div>
  `).join("");
  panel.classList.toggle("hidden", !panel.innerHTML);
}

function setStatus(message) {
  statusBox.textContent = message;
}

function formatMessage(message) {
  const map = {
    request_failed: "請求失敗",
    image_file_required: "缺少圖片檔案",
    empty_image: "圖片是空的",
    invalid_image: "圖片格式無法讀取",
    count_failed: "計數失敗",
    detect_failed: "偵測失敗",
    feedback_failed: "回報失敗",
    record_id_required: "缺少紀錄編號",
    record_not_found: "找不到紀錄",
    disc_detector_yolo: "使用計數模型",
    disc_detector_model_missing_using_hough_fallback: "計數模型未載入，使用備援流程",
    defect_classifier_svm: "使用瑕疵分類模型",
    defect_classifier_skipped_non_yellow_scene: "非黃底樣品圖，瑕疵模型略過",
    defect_classifier_model_missing_marking_review_as_suspect: "瑕疵模型未載入，待確認項目列為疑似",
    many_review_candidates_manual_check_recommended: "待確認項目較多，請人工複查",
    no_disc_candidates_detected: "未偵測到碟片候選",
  };

  if (!message) return "";
  if (map[message]) return map[message];
  if (message.startsWith("disc_detector_yolo_failed_using_hough_fallback")) {
    return "計數模型失敗，已改用備援流程";
  }
  if (message.startsWith("defect_classifier_svm_failed")) {
    return "瑕疵分類模型失敗，請人工複查";
  }
  return message;
}
