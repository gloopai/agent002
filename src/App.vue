<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from "vue";
import { getApi, hasApiBase, patchApi, postApi } from "./apiClient.js";

const typeConfig = {
  main: {
    label: "主图",
    nav: "主图任务",
    editorTitle: "主图生成界面",
    description: "适合天猫、淘宝、京东搜索结果页，重点是主体清晰、构图稳定、文案克制。",
    output: "候选主图",
    ratioOptions: ["1:1", "3:4"],
    moduleOptions: ["白底高级", "场景氛围", "活动促销", "极简无字"],
    referenceLabel: "参考产品图",
    referenceHint: "可上传竞品主图或风格参考图。",
    countOptions: [4, 8, 12],
  },
  detail: {
    label: "详情图",
    nav: "详情图任务",
    editorTitle: "详情图生成界面",
    description: "适合生成详情页长图，重点是首屏、卖点、场景、参数、保障模块顺序。",
    output: "详情长图模块",
    ratioOptions: ["750:3200", "750:5000", "3:4"],
    moduleOptions: ["五段式详情", "卖点强化", "参数说明", "对比导购"],
    referenceLabel: "参考详情图",
    referenceHint: "建议上传高转化详情长图，用于学习模块结构。",
    countOptions: [3, 5, 8],
  },
  clone: {
    label: "复刻",
    nav: "复刻任务",
    editorTitle: "复刻图生成界面",
    description: "参考图只学习构图、光感和版式，替换为当前商品主体，并提示相似度风险。",
    output: "复刻候选图",
    ratioOptions: ["1:1", "3:4", "16:9"],
    moduleOptions: ["构图复刻", "光感复刻", "版式复刻", "低相似安全版"],
    referenceLabel: "复刻参考图",
    referenceHint: "必须上传需要复刻的参考图。",
    countOptions: [2, 4, 8],
  },
};

const defaultNavItems = [
  { key: "home", label: "开始使用", count: "" },
  { key: "main", label: "主图任务", count: "12" },
  { key: "detail", label: "详情图任务", count: "9" },
  { key: "clone", label: "复刻任务", count: "5" },
  { key: "history", label: "全部历史", count: "38" },
  { key: "assets", label: "素材库", count: "264" },
  { key: "templates", label: "模板库", count: "48" },
  { key: "settings", label: "设置", count: "" },
];

const statusOptions = [
  { value: "all", label: "全部" },
  { value: "draft", label: "草稿" },
  { value: "planning", label: "方案" },
  { value: "generating", label: "生成中" },
  { value: "completed", label: "已完成" },
  { value: "failed", label: "失败" },
];
const platformOptions = ["天猫", "淘宝", "京东", "小红书"];

const account = reactive({
  mode: "mock",
  plan: "开源本地版",
  quota: 18,
  points: 500,
  apiStatus: "未配置真实出图 Key",
});

const activeView = ref("home");
const editorTaskId = ref("");
const toast = ref("");
const isPlanning = ref(false);
const isGenerating = ref(false);
const isLoading = ref(false);
const currentPlan = ref(null);
const typeApiMap = { main: "hero", detail: "detail", clone: "replica" };
const apiTypeMap = { hero: "main", detail: "detail", replica: "clone" };
const openSelect = ref("");
const bootstrapNav = ref([]);
const loadedHistory = ref([]);
const previewUrls = new Set();

const fallbackTasks = [
  {
    id: "T-1001",
    type: "main",
    product: "便携咖啡机",
    title: "便携咖啡机主图",
    status: "completed",
    owner: "运营 A",
    updatedAt: "06/03 01:24",
    version: "V3 白底高级",
    resultCount: 8,
    planReady: true,
    productCount: 6,
    referenceCount: 2,
    productImages: [],
    referenceImages: [],
    form: {
      category: "家居日用",
      platform: "天猫",
      audience: "年轻白领",
      sellingPoints: "一键萃取、轻巧便携、办公室/露营双场景。",
      designPrompt: "干净、高级、不要过多促销字，突出商品质感。",
      ratio: "1:1",
      style: "白底高级",
      count: 8,
    },
    versions: [
      { name: "V3 白底高级", time: "06/03 01:24", count: 8, status: "已交付" },
      { name: "V2 办公场景", time: "06/03 01:18", count: 8, status: "归档" },
      { name: "V1 初稿", time: "06/03 01:05", count: 8, status: "需修改" },
    ],
  },
  {
    id: "T-1002",
    type: "detail",
    product: "早教机",
    title: "早教机卖点详情图",
    status: "completed",
    owner: "设计 B",
    updatedAt: "06/02 22:10",
    version: "V2 五段式详情",
    resultCount: 5,
    planReady: true,
    productCount: 4,
    referenceCount: 1,
    productImages: [],
    referenceImages: [],
    form: {
      category: "母婴玩具",
      platform: "淘宝",
      audience: "家庭用户",
      sellingPoints: "护眼屏幕、双语启蒙、故事机、可充电。",
      designPrompt: "详情页按首屏、功能、场景、参数、售后组织。",
      ratio: "750:3200",
      style: "五段式详情",
      count: 5,
    },
    versions: [
      { name: "V2 五段式详情", time: "06/02 22:10", count: 5, status: "已交付" },
      { name: "V1 初稿", time: "06/02 21:54", count: 5, status: "归档" },
    ],
  },
  {
    id: "T-1003",
    type: "clone",
    product: "吹风机",
    title: "吹风机白底复刻",
    status: "draft",
    owner: "运营 A",
    updatedAt: "06/02 18:32",
    version: "草稿",
    resultCount: 0,
    planReady: false,
    productCount: 3,
    referenceCount: 1,
    productImages: [],
    referenceImages: [],
    form: {
      category: "美妆个护",
      platform: "京东",
      audience: "品质型消费者",
      sellingPoints: "高速马达、低噪音、负离子护发。",
      designPrompt: "保留参考图构图，替换为当前商品，降低相似度风险。",
      ratio: "1:1",
      style: "低相似安全版",
      count: 4,
    },
    versions: [],
  },
  {
    id: "T-1004",
    type: "main",
    product: "宠物碗",
    title: "宠物碗 618 主图",
    status: "failed",
    owner: "运营 C",
    updatedAt: "昨天",
    version: "V2 活动氛围",
    resultCount: 4,
    planReady: false,
    productCount: 5,
    referenceCount: 2,
    productImages: [],
    referenceImages: [],
    form: {
      category: "宠物用品",
      platform: "天猫",
      audience: "家庭用户",
      sellingPoints: "防滑、防溢、陶瓷材质、易清洗。",
      designPrompt: "618 活动氛围，但不要遮挡商品主体。",
      ratio: "1:1",
      style: "活动促销",
      count: 8,
    },
    versions: [{ name: "V2 活动氛围", time: "昨天", count: 4, status: "失败" }],
  },
];

const tasks = reactive(JSON.parse(JSON.stringify(fallbackTasks)));

const fallbackAssets = [
  { name: "商品图", count: 126, desc: "生成主体，必须清晰完整。" },
  { name: "参考产品图", count: 64, desc: "用于学习构图、光感和风格。" },
  { name: "参考详情图", count: 28, desc: "用于复用详情页模块结构。" },
  { name: "生成结果", count: 819, desc: "可下载、再次修改或作为参考。" },
];

const fallbackTemplates = [
  { taskType: "main", type: "主图", name: "白底高级主图", desc: "小家电、家居、数码配件通用。", style: "白底高级", ratio: "1:1" },
  { taskType: "main", type: "主图", name: "618 促销主图", desc: "强利益点、活动色块、平台活动氛围。", style: "活动促销", ratio: "1:1" },
  { taskType: "detail", type: "详情图", name: "详情页五段式", desc: "首屏、卖点、场景、参数、保障。", style: "五段式详情", ratio: "750:3200" },
  { taskType: "clone", type: "复刻", name: "低相似安全复刻", desc: "保留版式节奏，降低相似度风险。", style: "低相似安全版", ratio: "1:1" },
];

const assets = ref(JSON.parse(JSON.stringify(fallbackAssets)));
const templates = ref(JSON.parse(JSON.stringify(fallbackTemplates)));

const filters = reactive({ query: "", status: "all" });

const navItems = computed(() => {
  const apiNav = bootstrapNav.value.length
    ? [
        { key: "home", label: "开始使用", count: "" },
        ...bootstrapNav.value.map((item) => ({
          key: apiTypeMap[item.id] ?? item.id,
          label: item.label,
          count: "",
        })),
      ]
    : defaultNavItems;

  return apiNav.map((item) => ({
    ...item,
    count: navCount(item.key),
  }));
});
const editingTask = computed(() => tasks.find((task) => task.id === editorTaskId.value));
const editingConfig = computed(() => typeConfig[editingTask.value?.type] ?? typeConfig.main);
const currentType = computed(() => (["main", "detail", "clone"].includes(activeView.value) ? activeView.value : "main"));
const currentConfig = computed(() => typeConfig[currentType.value]);
const typeTasks = computed(() =>
  tasks
    .filter((task) => task.type === currentType.value)
    .filter((task) => filters.status === "all" || task.status === filters.status)
    .filter((task) => !filters.query || task.title.includes(filters.query) || task.product.includes(filters.query) || task.id.includes(filters.query))
);
const historyRows = computed(() =>
  loadedHistory.value.length
    ? loadedHistory.value
    : tasks.flatMap((task) =>
        task.versions.map((version) => ({
          ...version,
          task,
          product: task.product,
          type: task.type,
          versionName: version.name,
          count: version.count,
          downloadUrl: version.downloadUrl,
        }))
      )
);
const stats = computed(() => ({
  total: tasks.length,
  done: tasks.filter((task) => task.status === "completed").length,
  draft: tasks.filter((task) => task.status === "draft").length,
  running: tasks.filter((task) => ["planning", "generating"].includes(task.status)).length,
}));
const plan = computed(() => {
  if (currentPlan.value) return currentPlan.value;
  const task = editingTask.value;
  const config = editingConfig.value;
  return {
    title: `${task?.product || "未命名商品"}${config.label}设计方案`,
    strategy: [
      `围绕“${task?.form.sellingPoints || "商品卖点"}”建立视觉层级。`,
      `平台为 ${task?.form.platform || "天猫"}，目标人群是 ${task?.form.audience || "品质型消费者"}。`,
      config.label === "详情图" ? "按长图模块组织内容，先看结构再生成。" : "先确认构图和文案层级，再消耗额度生成图片。",
    ],
    checklist: config.label === "复刻" ? ["主体替换完成", "相似度风险可控", "文字可读", "平台比例正确"] : ["商品主体完整", "文字可读", "平台规则通过", "交付尺寸正确"],
  };
});

function statusText(status) {
  return { completed: "已完成", planning: "方案待确认", generating: "生成中", draft: "草稿", failed: "失败" }[status] ?? status;
}

function navCount(key) {
  if (key === "home" || key === "settings") return "";
  if (["main", "detail", "clone"].includes(key)) return String(tasks.filter((task) => task.type === key).length);
  if (key === "history") return String(historyRows.value.length);
  if (key === "assets") return String(assets.value.reduce((sum, asset) => sum + Number(asset.count || 0), 0));
  if (key === "templates") return String(templates.value.length);
  return "";
}

function formatTime(value) {
  if (!value) return "刚刚";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  const hour = String(date.getHours()).padStart(2, "0");
  const minute = String(date.getMinutes()).padStart(2, "0");
  return `${month}/${day} ${hour}:${minute}`;
}

function versionName(version, style = "") {
  if (!version) return "草稿";
  const number = version.version ?? version.name ?? "";
  return String(number).startsWith("V") ? String(number) : `V${number}${style ? ` ${style}` : ""}`;
}

function normalizeTask(apiTask) {
  const type = apiTypeMap[apiTask.task_type] ?? apiTask.type ?? "main";
  const config = typeConfig[type] ?? typeConfig.main;
  const latest = apiTask.latest_version;
  const imageCount = Number(apiTask.image_count ?? apiTask.form?.count ?? config.countOptions[0]);
  const versions = (apiTask.versions ?? (latest ? [latest] : [])).map((version) => ({
    name: versionName(version, apiTask.style || config.moduleOptions[0]),
    time: formatTime(version.created_at ?? version.time),
    count: version.results?.length ?? imageCount,
    status: statusText(version.status),
    downloadUrl: version.download_url,
    coverUrl: version.cover_url,
  }));

  return {
    id: apiTask.id,
    type,
    product: apiTask.product_name ?? apiTask.product ?? "未命名商品",
    title: apiTask.title ?? `${apiTask.product_name ?? "未命名商品"}${config.label}任务`,
    status: apiTask.status ?? "draft",
    owner: apiTask.owner ?? "我",
    updatedAt: formatTime(apiTask.updated_at ?? apiTask.updatedAt),
    version: latest ? versionName(latest, apiTask.style || config.moduleOptions[0]) : apiTask.version ?? "草稿",
    resultCount: latest?.results?.length ?? (apiTask.status === "completed" ? imageCount : 0),
    planReady: ["planning", "completed"].includes(apiTask.status),
    productCount: apiTask.asset_ids?.length ?? apiTask.productCount ?? 1,
    referenceCount: apiTask.referenceCount ?? 0,
    productImages: apiTask.productImages ?? [],
    referenceImages: apiTask.referenceImages ?? [],
    downloadUrl: apiTask.download_url,
    coverUrl: apiTask.cover_url,
    results: latest?.results ?? [],
    form: {
      category: apiTask.category ?? apiTask.form?.category ?? "家居日用",
      platform: apiTask.platform ?? "天猫",
      audience: apiTask.audience ?? apiTask.form?.audience ?? "品质型消费者",
      sellingPoints: apiTask.product_info ?? apiTask.form?.sellingPoints ?? "",
      designPrompt: apiTask.design_prompt ?? apiTask.form?.designPrompt ?? "",
      ratio: apiTask.ratio ?? config.ratioOptions[0],
      style: apiTask.style ?? config.moduleOptions[0],
      count: imageCount,
    },
    versions,
  };
}

function taskPayload(task) {
  return {
    task_id: task.id?.startsWith("task-") ? task.id : undefined,
    task_type: typeApiMap[task.type],
    task_kind: editingConfig.value.label,
    title: task.title,
    product_name: task.product,
    product_info: task.form.sellingPoints,
    design_prompt: task.form.designPrompt,
    platform: task.form.platform,
    ratio: task.form.ratio,
    image_count: task.form.count,
    language: "中文",
    model: "IMG-2",
    template_id: task.templateId ?? "",
  };
}

function apiTaskPayload(task) {
  const payload = taskPayload(task);
  delete payload.task_id;
  return payload;
}

function normalizeAssets(items) {
  if (!items?.length) return JSON.parse(JSON.stringify(fallbackAssets));
  const labels = {
    product: ["商品图", "生成主体，必须清晰完整。"],
    reference: ["参考产品图", "用于学习构图、光感和风格。"],
    detail_reference: ["参考详情图", "用于复用详情页模块结构。"],
    result: ["生成结果", "可下载、再次修改或作为参考。"],
  };
  const grouped = items.reduce((acc, item) => {
    acc[item.type] = (acc[item.type] ?? 0) + 1;
    return acc;
  }, {});
  return Object.entries(labels).map(([type, [name, desc]]) => ({ name, count: grouped[type] ?? 0, desc }));
}

function normalizeTemplates(items) {
  if (!items?.length) return JSON.parse(JSON.stringify(fallbackTemplates));
  return items.map((item) => ({
    taskType: apiTypeMap[item.task_type] ?? "main",
    type: typeConfig[apiTypeMap[item.task_type] ?? "main"]?.label ?? item.task_type,
    name: item.name,
    desc: item.prompt_hint ?? item.style_tags?.join("、") ?? "模板参数和质检规则。",
    style: item.style_tags?.[0] ?? typeConfig[apiTypeMap[item.task_type] ?? "main"]?.moduleOptions?.[0],
    ratio: item.ratio,
    templateId: item.id,
  }));
}

function normalizeHistory(items) {
  return (items ?? []).map((item) => {
    const type = apiTypeMap[item.task_type] ?? "main";
    const config = typeConfig[type] ?? typeConfig.main;
    return {
      ...item,
      task: {
        id: item.task_id,
        type,
        product: item.product_name,
        title: item.task_title,
        status: item.status,
        owner: "我",
        updatedAt: formatTime(item.created_at),
        version: versionName(item, config.moduleOptions[0]),
        resultCount: item.results?.length ?? 1,
        planReady: item.status !== "draft",
        productCount: 1,
        referenceCount: type === "clone" ? 1 : 0,
        productImages: [],
        referenceImages: [],
        form: {
          category: "家居日用",
          platform: item.platform ?? "天猫",
          audience: "品质型消费者",
          sellingPoints: "",
          designPrompt: item.summary ?? "",
          ratio: item.ratio ?? config.ratioOptions[0],
          style: config.moduleOptions[0],
          count: item.results?.length ?? 1,
        },
        versions: [],
      },
      product: item.product_name,
      type,
      versionName: versionName(item),
      count: item.results?.length ?? 1,
      downloadUrl: item.download_url,
      statusLabel: statusText(item.status),
    };
  });
}

function canDownloadTask(task) {
  return task.status === "completed" && task.resultCount > 0 && task.versions.length > 0;
}

function canDownloadVersion(row) {
  return (row.status === "completed" || row.statusLabel === "已完成" || row.status === "已交付") && (row.downloadUrl || row.count > 0);
}

function resultItems(task) {
  if (task?.results?.length) {
    return task.results.map((result, index) => ({
      id: result.id ?? `${task.id}-result-${index}`,
      url: result.thumbnail ?? result.url,
      label: result.labels?.join(" / ") ?? `${typeConfig[task.type].label} ${index + 1}`,
    }));
  }
  return Array.from({ length: task?.resultCount ?? 0 }, (_, index) => ({
    id: `${task.id}-mock-${index}`,
    url: "",
    label: `${typeConfig[task.type].label} ${index + 1}`,
  }));
}

function imageFieldFromCount(field) {
  return field === "productCount" ? "productImages" : "referenceImages";
}

function releasePreviewImages(task, imageField) {
  for (const image of task?.[imageField] ?? []) {
    if (image.url && previewUrls.has(image.url)) {
      URL.revokeObjectURL(image.url);
      previewUrls.delete(image.url);
    }
  }
}

function imagePreviewItems(task, field) {
  return task?.[imageFieldFromCount(field)] ?? [];
}

function uploadLimit(field) {
  return field === "productCount" ? 10 : 5;
}

function removeUploadImage(field, imageId) {
  if (!editingTask.value) return;
  const imageField = imageFieldFromCount(field);
  const currentImages = editingTask.value[imageField] ?? [];
  const image = currentImages.find((item) => item.id === imageId);
  if (image?.url && previewUrls.has(image.url)) {
    URL.revokeObjectURL(image.url);
    previewUrls.delete(image.url);
  }
  editingTask.value[imageField] = currentImages.filter((item) => item.id !== imageId);
  editingTask.value[field] = editingTask.value[imageField].length;
  editingTask.value.updatedAt = "刚刚";
}

function showToast(message) {
  toast.value = message;
  setTimeout(() => {
    if (toast.value === message) toast.value = "";
  }, 1800);
}

function replaceTasks(nextTasks) {
  tasks.splice(0, tasks.length, ...nextTasks);
}

function withLocalImagePreviews(task) {
  const current = tasks.find((item) => item.id === task.id);
  if (!current) return task;
  return {
    ...task,
    productImages: current.productImages?.length ? current.productImages : task.productImages,
    referenceImages: current.referenceImages?.length ? current.referenceImages : task.referenceImages,
    productCount: current.productImages?.length ? current.productImages.length : task.productCount,
    referenceCount: current.referenceImages?.length ? current.referenceImages.length : task.referenceCount,
  };
}

async function loadInitialData() {
  if (!hasApiBase()) {
    account.mode = "mock";
    account.apiStatus = "未配置 VITE_API_BASE_URL，使用本地 mock";
    return;
  }

  isLoading.value = true;
  try {
    const [bootstrap, taskData, historyData, assetData, templateData, settingsData] = await Promise.all([
      getApi("/api/bootstrap"),
      getApi("/api/tasks"),
      getApi("/api/history"),
      getApi("/api/assets"),
      getApi("/api/templates"),
      getApi("/api/settings"),
    ]);

    bootstrapNav.value = bootstrap?.navigation ?? [];
    replaceTasks((taskData?.items ?? []).map(normalizeTask));
    loadedHistory.value = normalizeHistory(historyData?.items ?? []);
    assets.value = normalizeAssets(assetData?.items ?? []);
    templates.value = normalizeTemplates(templateData?.items ?? []);

    const runtime = bootstrap?.runtime ?? {};
    const settings = settingsData ?? bootstrap?.settings ?? {};
    account.mode = runtime.mode ?? settings.crewai?.mode ?? "api";
    account.plan = settings.workspace?.name ?? "开源本地版";
    account.quota = Number(settings.generation?.image_count ?? account.quota);
    account.apiStatus = runtime.image_key_configured ? "图片生成 Key 已配置" : "API 已连接，图片生成使用 mock";
  } catch {
    account.mode = "mock";
    account.apiStatus = "API 不可用，已回退本地 mock";
    bootstrapNav.value = [];
    replaceTasks(JSON.parse(JSON.stringify(fallbackTasks)));
    loadedHistory.value = [];
    assets.value = JSON.parse(JSON.stringify(fallbackAssets));
    templates.value = JSON.parse(JSON.stringify(fallbackTemplates));
    showToast("API 不可用，已使用本地 mock");
  } finally {
    isLoading.value = false;
  }
}

async function refreshTaskData() {
  if (!hasApiBase()) return;
  try {
    const [taskData, historyData] = await Promise.all([getApi("/api/tasks"), getApi("/api/history")]);
    replaceTasks((taskData?.items ?? []).map(normalizeTask).map(withLocalImagePreviews));
    loadedHistory.value = normalizeHistory(historyData?.items ?? []);
  } catch {
    account.apiStatus = "API 同步失败，继续使用本地状态";
  }
}

function setView(view) {
  activeView.value = view;
  editorTaskId.value = "";
  currentPlan.value = null;
  openSelect.value = "";
  filters.status = "all";
}

function toggleSelect(name) {
  openSelect.value = openSelect.value === name ? "" : name;
}

function chooseSelect(name, setter) {
  setter();
  openSelect.value = "";
}

function closeSelectOnOutsideClick(event) {
  if (!event.target?.closest?.(".fake-select")) openSelect.value = "";
}

function closeSelectOnEscape(event) {
  if (event.key === "Escape") openSelect.value = "";
}

async function createTask(type) {
  const id = `local-${Date.now()}`;
  const config = typeConfig[type];
  const task = {
    id,
    type,
    product: "未命名商品",
    title: `未命名${config.label}任务`,
    status: "draft",
    owner: "我",
    updatedAt: "刚刚",
    version: "草稿",
    resultCount: 0,
    planReady: false,
    productCount: 0,
    referenceCount: 0,
    productImages: [],
    referenceImages: [],
    form: {
      category: "家居日用",
      platform: "天猫",
      audience: "品质型消费者",
      sellingPoints: "",
      designPrompt: "",
      ratio: config.ratioOptions[0],
      style: config.moduleOptions[0],
      count: config.countOptions[1] ?? config.countOptions[0],
    },
    versions: [],
  };
  tasks.unshift(task);
  activeView.value = type;
  editorTaskId.value = id;
  currentPlan.value = null;
  await saveTask(task, { silent: true });
}

function editTask(task) {
  activeView.value = task.type;
  editorTaskId.value = task.id;
  currentPlan.value = null;
}

function updateUpload(event, field) {
  const files = Array.from(event.target.files ?? []);
  if (!editingTask.value) return;
  const imageField = imageFieldFromCount(field);
  const limit = uploadLimit(field);
  const currentImages = editingTask.value[imageField] ?? [];
  const remainingSlots = Math.max(0, limit - currentImages.length);
  const nextImages = files.slice(0, remainingSlots).map((file, index) => {
    const url = URL.createObjectURL(file);
    previewUrls.add(url);
    return {
      id: `${field}-${Date.now()}-${currentImages.length + index}`,
      name: file.name,
      url,
      size: file.size,
    };
  });
  editingTask.value[imageField] = [...currentImages, ...nextImages];
  editingTask.value[field] = editingTask.value[imageField].length;
  editingTask.value.updatedAt = "刚刚";
  event.target.value = "";
  if (files.length > remainingSlots) showToast(`最多只能上传 ${limit} 张，已保留前 ${limit} 张`);
}

async function saveTask(task = editingTask.value, options = {}) {
  if (!task) return;
  task.title = task.product ? `${task.product}${typeConfig[task.type].label}任务` : task.title;
  task.updatedAt = "刚刚";

  if (!hasApiBase()) {
    if (!options.silent) showToast("草稿已保存到本地 mock");
    return;
  }

  try {
    const isPersistedTask = task.id?.startsWith("task-");
    const saved = isPersistedTask
      ? await patchApi(`/api/tasks/${task.id}`, apiTaskPayload(task))
      : await postApi("/api/tasks", apiTaskPayload(task));
    const normalized = withLocalImagePreviews(normalizeTask(saved));
    const index = tasks.findIndex((item) => item.id === task.id);
    if (index >= 0) tasks.splice(index, 1, normalized);
    else tasks.unshift(normalized);
    editorTaskId.value = normalized.id;
    activeView.value = normalized.type;
    await refreshTaskData();
    if (!options.silent) showToast("草稿已通过 API 保存");
  } catch {
    account.apiStatus = "API 保存失败，已保留本地草稿";
    if (!options.silent) showToast("API 保存失败，已保留本地草稿");
  }
}

async function generatePlan() {
  if (!editingTask.value) return;
  if (!editingTask.value.product || editingTask.value.product === "未命名商品" || !editingTask.value.form.sellingPoints) {
    showToast("请先填写商品名称和核心卖点");
    return;
  }
  if (!editingTask.value.productCount) {
    showToast("请先上传至少 1 张商品图");
    return;
  }
  if (editingTask.value.type === "clone" && !editingTask.value.referenceCount) {
    showToast("复刻任务需要上传参考图");
    return;
  }
  isPlanning.value = true;
  editingTask.value.status = "planning";
  editingTask.value.planReady = false;
  showToast("正在生成可确认方案");
  currentPlan.value = null;
  if (hasApiBase()) {
    try {
      currentPlan.value = await postApi("/api/design-plan", taskPayload(editingTask.value));
    } catch {
      currentPlan.value = null;
      account.apiStatus = "方案 API 不可用，已使用本地 mock";
    }
  }
  if (!currentPlan.value) await new Promise((resolve) => setTimeout(resolve, 500));
  isPlanning.value = false;
  editingTask.value.planReady = true;
  showToast("方案已生成，请确认后再出图");
}

async function confirmGenerate() {
  if (!editingTask.value) return;
  if (!editingTask.value.planReady) {
    showToast("请先生成并确认设计方案");
    return;
  }
  if (account.quota <= 0) {
    showToast("任务额度不足，请先配置或充值");
    return;
  }
  isGenerating.value = true;
  account.quota -= 1;
  editingTask.value.status = "generating";
  showToast("已确认方案，开始 mock 出图");
  let resultCount = editingTask.value.form.count;
  let versionPayload = null;
  if (hasApiBase()) {
    try {
      versionPayload = await postApi("/api/generation-results", taskPayload(editingTask.value));
      resultCount = versionPayload?.results?.length || resultCount;
    } catch {
      account.apiStatus = "生成 API 不可用，已使用本地 mock";
      await new Promise((resolve) => setTimeout(resolve, 700));
    }
  } else {
    await new Promise((resolve) => setTimeout(resolve, 700));
  }
  const task = editingTask.value;
  task.status = "completed";
  task.resultCount = resultCount;
  task.results = versionPayload?.results ?? task.results ?? [];
  task.downloadUrl = versionPayload?.download_url ?? task.downloadUrl;
  task.coverUrl = versionPayload?.cover_url ?? task.coverUrl;
  task.version = versionPayload ? versionName(versionPayload, task.form.style) : `V${task.versions.length + 1} ${task.form.style}`;
  task.updatedAt = "刚刚";
  task.versions.unshift({
    name: task.version,
    time: "刚刚",
    count: task.resultCount,
    status: "已交付",
    downloadUrl: task.downloadUrl,
    coverUrl: task.coverUrl,
  });
  isGenerating.value = false;
  if (hasApiBase()) await refreshTaskData();
}

function downloadTask(task) {
  if (!canDownloadTask(task)) {
    showToast("当前任务还没有可下载结果");
    return;
  }
  showToast(task.downloadUrl ? `已获取下载地址：${task.downloadUrl}` : `已模拟下载 ${task.title} 的 ${task.resultCount} 张图片`);
}

function downloadVersion(row) {
  if (!canDownloadVersion(row)) {
    showToast("该版本不是可下载结果");
    return;
  }
  showToast(row.downloadUrl ? `已获取下载地址：${row.downloadUrl}` : `已模拟下载 ${row.task.product} ${row.versionName ?? row.name}，共 ${row.count} 张`);
}

function copyTask(task) {
  const clone = JSON.parse(JSON.stringify(task));
  clone.id = `local-${Date.now()}`;
  clone.title = `${task.title} 副本`;
  clone.status = "draft";
  clone.updatedAt = "刚刚";
  clone.version = "草稿";
  tasks.unshift(clone);
  editTask(clone);
}

async function useTemplate(template) {
  const taskType = template.taskType ?? "main";
  await createTask(taskType);
  const task = editingTask.value;
  if (!task) return;
  const config = typeConfig[taskType] ?? typeConfig.main;
  task.form.style = config.moduleOptions.includes(template.style) ? template.style : config.moduleOptions[0];
  task.form.ratio = config.ratioOptions.includes(template.ratio) ? template.ratio : config.ratioOptions[0];
  task.form.designPrompt = template.desc;
  task.templateId = template.templateId;
  await saveTask(task, { silent: true });
  showToast(`已用模板创建${config.label}任务`);
}

onMounted(() => {
  loadInitialData();
  window.addEventListener("click", closeSelectOnOutsideClick);
  window.addEventListener("keydown", closeSelectOnEscape);
});

onBeforeUnmount(() => {
  for (const url of previewUrls) URL.revokeObjectURL(url);
  previewUrls.clear();
  window.removeEventListener("click", closeSelectOnOutsideClick);
  window.removeEventListener("keydown", closeSelectOnEscape);
});
</script>

<template>
  <div v-if="toast" class="toast">{{ toast }}</div>
  <div class="app-shell">
    <aside class="sidebar">
      <div class="brand">
        <div class="brand-mark">映</div>
        <div>
          <strong>映造 AI</strong>
          <span>开源电商图片生成工具</span>
        </div>
      </div>

      <nav class="nav-list" aria-label="主导航">
        <button v-for="item in navItems" :key="item.key" type="button" :class="{ active: activeView === item.key }" @click="setView(item.key)">
          <span>{{ item.label }}</span>
          <b v-if="item.count">{{ item.count }}</b>
        </button>
      </nav>

      <div class="sidebar-card">
        <b>{{ account.plan }}</b>
        <p>{{ account.mode }} 模式运行，接入 Key 后可真实生成。</p>
      </div>
    </aside>

    <main class="main">
      <header class="topbar">
        <div>
          <p class="eyebrow">Ecommerce image operations</p>
          <h1 v-if="activeView === 'home'">开始生成电商图片</h1>
          <h1 v-else-if="['main', 'detail', 'clone'].includes(activeView)">{{ editingTask ? editingConfig.editorTitle : currentConfig.nav }}</h1>
          <h1 v-else-if="activeView === 'history'">全部历史</h1>
          <h1 v-else-if="activeView === 'assets'">商品素材库</h1>
          <h1 v-else-if="activeView === 'templates'">模板库</h1>
          <h1 v-else>用量、模型与开源设置</h1>
        </div>
        <div class="account-bar">
          <span>额度 <b>{{ account.quota }}</b></span>
          <span>积分 <b>{{ account.points }}</b></span>
          <span>{{ account.apiStatus }}</span>
        </div>
      </header>

      <section class="stats">
        <article><span>总任务</span><b>{{ stats.total }}</b></article>
        <article><span>生成中</span><b>{{ stats.running }}</b></article>
        <article><span>已完成</span><b>{{ stats.done }}</b></article>
        <article><span>草稿</span><b>{{ stats.draft }}</b></article>
      </section>

      <section v-if="activeView === 'home'" class="page-grid">
        <article class="panel span-2">
          <div class="panel-head">
            <div>
              <h2>新手三步开始</h2>
              <p>先选择图片类型，再上传商品图，最后确认方案并生成。</p>
            </div>
          </div>
          <div class="start-grid">
            <button v-for="(config, key) in typeConfig" :key="key" class="start-card" type="button" @click="createTask(key)">
              <b>{{ config.nav }}</b>
              <span>{{ config.description }}</span>
            </button>
          </div>
        </article>
        <aside class="panel">
          <div class="panel-head"><h2>操作路径</h2></div>
          <ol class="steps">
              <li>先选择主图、详情图或复刻任务。</li>
              <li>上传商品图，复刻任务还需要上传参考图。</li>
            <li>填写卖点、人群、平台和设计要求。</li>
            <li>先生成方案，确认后再出图。</li>
            <li>结果进入历史，可下载和复用。</li>
          </ol>
        </aside>
      </section>

      <section v-else-if="['main', 'detail', 'clone'].includes(activeView) && !editingTask" class="page-grid">
        <article class="panel span-3">
          <div class="panel-head">
            <div>
              <h2>{{ currentConfig.nav }}</h2>
              <p>{{ currentConfig.description }}</p>
            </div>
            <button class="primary-btn" type="button" @click="createTask(currentType)">新建{{ currentConfig.label }}任务</button>
          </div>
          <div class="filters">
            <input v-model="filters.query" type="search" placeholder="搜索商品 / 任务 ID" />
            <div class="fake-select" :class="{ open: openSelect === 'status' }">
              <button class="fake-select-trigger" type="button" @click="toggleSelect('status')">
                <span>{{ statusOptions.find((option) => option.value === filters.status)?.label }}</span>
                <b>⌄</b>
              </button>
              <div class="fake-select-menu">
                <button
                  v-for="option in statusOptions"
                  :key="option.value"
                  type="button"
                  :class="{ active: filters.status === option.value }"
                  @click="chooseSelect('status', () => { filters.status = option.value })"
                >
                  {{ option.label }}
                </button>
              </div>
            </div>
          </div>
          <div class="task-table">
            <div class="table-row table-head"><span>任务</span><span>最近版本</span><span>状态</span><span>更新时间</span><span>操作</span></div>
            <div v-for="task in typeTasks" :key="task.id" class="table-row">
              <strong>{{ task.title }}</strong>
              <span>{{ task.version }}</span>
              <span class="status" :data-status="task.status">{{ statusText(task.status) }}</span>
              <span>{{ task.updatedAt }}</span>
              <span class="row-actions">
                <button type="button" @click="editTask(task)">编辑</button>
                <button v-if="canDownloadTask(task)" type="button" @click="downloadTask(task)">下载</button>
                <button v-else-if="task.status === 'failed'" type="button" @click="editTask(task)">重试</button>
                <button v-else type="button" @click="editTask(task)">继续</button>
              </span>
            </div>
          </div>
        </article>
      </section>

      <section v-else-if="editingTask" class="editor-layout">
        <section class="panel editor-main">
          <div class="panel-head">
            <div>
              <h2>{{ editingTask.title }}</h2>
              <p>{{ editingConfig.description }}</p>
            </div>
            <button class="secondary-btn" type="button" @click="editorTaskId = ''">返回列表</button>
          </div>

          <div class="form-grid">
            <label>
              <span>商品名称</span>
              <input v-model="editingTask.product" @input="editingTask.title = `${editingTask.product}${editingConfig.label}任务`" />
            </label>
            <label>
              <span>平台</span>
              <div class="fake-select" :class="{ open: openSelect === 'platform' }">
                <button class="fake-select-trigger" type="button" @click="toggleSelect('platform')">
                  <span>{{ editingTask.form.platform }}</span>
                  <b>⌄</b>
                </button>
                <div class="fake-select-menu">
                  <button
                    v-for="option in platformOptions"
                    :key="option"
                    type="button"
                    :class="{ active: editingTask.form.platform === option }"
                    @click="chooseSelect('platform', () => { editingTask.form.platform = option })"
                  >
                    {{ option }}
                  </button>
                </div>
              </div>
            </label>
            <label>
              <span>品类</span>
              <input v-model="editingTask.form.category" />
            </label>
            <label>
              <span>目标人群</span>
              <input v-model="editingTask.form.audience" />
            </label>
            <label class="wide">
              <span>核心卖点</span>
              <textarea v-model="editingTask.form.sellingPoints" placeholder="建议包含核心卖点、规格参数、适用场景、竞品差异。"></textarea>
            </label>
            <label class="wide">
              <span>设计要求</span>
              <textarea v-model="editingTask.form.designPrompt" placeholder="例如：干净、高级、突出商品质感，不要过多促销字。"></textarea>
            </label>
          </div>

          <div class="upload-grid">
            <label class="upload-box" :class="{ filled: editingTask.productCount }">
              <input type="file" accept="image/*" multiple @change="updateUpload($event, 'productCount')" />
              <b>商品图上传</b>
              <span>必填，当前 {{ editingTask.productCount }} / 10 张</span>
              <div v-if="imagePreviewItems(editingTask, 'productCount').length" class="upload-preview-list">
                <figure v-for="image in imagePreviewItems(editingTask, 'productCount')" :key="image.id">
                  <img :src="image.url" :alt="image.name" />
                  <button type="button" :aria-label="`删除${image.name}`" @click.stop.prevent="removeUploadImage('productCount', image.id)">×</button>
                </figure>
              </div>
            </label>
            <label class="upload-box" :class="{ filled: editingTask.referenceCount }">
              <input type="file" accept="image/*" multiple @change="updateUpload($event, 'referenceCount')" />
              <b>{{ editingConfig.referenceLabel }}</b>
              <span>{{ editingConfig.referenceHint }} 当前 {{ editingTask.referenceCount }} / 5 张</span>
              <div v-if="imagePreviewItems(editingTask, 'referenceCount').length" class="upload-preview-list">
                <figure v-for="image in imagePreviewItems(editingTask, 'referenceCount')" :key="image.id">
                  <img :src="image.url" :alt="image.name" />
                  <button type="button" :aria-label="`删除${image.name}`" @click.stop.prevent="removeUploadImage('referenceCount', image.id)">×</button>
                </figure>
              </div>
            </label>
          </div>

          <div class="config-grid">
            <label>
              <span>生成样式</span>
              <div class="fake-select" :class="{ open: openSelect === 'style' }">
                <button class="fake-select-trigger" type="button" @click="toggleSelect('style')">
                  <span>{{ editingTask.form.style }}</span>
                  <b>⌄</b>
                </button>
                <div class="fake-select-menu">
                  <button
                    v-for="option in editingConfig.moduleOptions"
                    :key="option"
                    type="button"
                    :class="{ active: editingTask.form.style === option }"
                    @click="chooseSelect('style', () => { editingTask.form.style = option })"
                  >
                    {{ option }}
                  </button>
                </div>
              </div>
            </label>
            <label>
              <span>图片比例</span>
              <div class="fake-select" :class="{ open: openSelect === 'ratio' }">
                <button class="fake-select-trigger" type="button" @click="toggleSelect('ratio')">
                  <span>{{ editingTask.form.ratio }}</span>
                  <b>⌄</b>
                </button>
                <div class="fake-select-menu">
                  <button
                    v-for="option in editingConfig.ratioOptions"
                    :key="option"
                    type="button"
                    :class="{ active: editingTask.form.ratio === option }"
                    @click="chooseSelect('ratio', () => { editingTask.form.ratio = option })"
                  >
                    {{ option }}
                  </button>
                </div>
              </div>
            </label>
            <label>
              <span>生成数量</span>
              <div class="fake-select" :class="{ open: openSelect === 'count' }">
                <button class="fake-select-trigger" type="button" @click="toggleSelect('count')">
                  <span>{{ editingTask.form.count }} 张</span>
                  <b>⌄</b>
                </button>
                <div class="fake-select-menu">
                  <button
                    v-for="option in editingConfig.countOptions"
                    :key="option"
                    type="button"
                    :class="{ active: editingTask.form.count === option }"
                    @click="chooseSelect('count', () => { editingTask.form.count = option })"
                  >
                    {{ option }} 张
                  </button>
                </div>
              </div>
            </label>
          </div>

          <div class="toolbar">
            <button class="secondary-btn" type="button" @click="saveTask()">保存草稿</button>
            <button class="primary-btn" type="button" :disabled="isPlanning" @click="generatePlan">{{ isPlanning ? "生成中" : editingTask.planReady ? "重新生成方案" : "生成设计方案" }}</button>
          </div>
        </section>

        <aside class="panel result-panel">
          <div class="panel-head">
            <div>
              <h2>方案与结果</h2>
              <p>{{ editingConfig.output }} · {{ statusText(editingTask.status) }}</p>
            </div>
          </div>
          <article class="plan-card">
            <b>{{ plan.title }}</b>
            <ol>
              <li v-for="item in plan.strategy" :key="item">{{ item }}</li>
            </ol>
            <div class="checklist">
              <span v-for="item in plan.checklist" :key="item">{{ item }}</span>
            </div>
            <button class="primary-btn" type="button" :disabled="isGenerating || !editingTask.planReady" @click="confirmGenerate">{{ isGenerating ? "正在生成" : "确认并生成" }}</button>
          </article>

          <div v-if="editingTask.resultCount > 0" class="preview-grid">
            <article v-for="item in resultItems(editingTask)" :key="item.id" class="mock-image">
              <img v-if="item.url" :src="item.url" :alt="`${editingTask.product}${item.label}`" />
              <b>{{ editingTask.product }}</b>
              <span>{{ item.label }}</span>
            </article>
          </div>
          <div v-else class="empty-result">
            <b>等待生成结果</b>
            <span>先生成设计方案，确认后这里会展示候选图片。</span>
          </div>

          <div class="version-box">
            <h3>版本历史</h3>
            <div v-for="version in editingTask.versions" :key="version.name" class="version-row">
              <span>{{ version.name }}</span>
              <b>{{ version.status }}</b>
            </div>
            <p v-if="!editingTask.versions.length">暂无版本，生成后自动进入历史。</p>
          </div>
        </aside>
      </section>

      <section v-else-if="activeView === 'history'" class="page-grid">
        <article class="panel span-3">
          <div class="panel-head">
            <div>
              <h2>全部历史</h2>
              <p>包含所有主图、详情图、复刻图任务的版本、结果和下载记录。</p>
            </div>
            <button class="primary-btn" type="button" @click="showToast('已模拟批量下载历史图片')">批量下载</button>
          </div>
          <div class="task-table">
            <div class="table-row table-head"><span>历史记录</span><span>类型</span><span>版本</span><span>结果</span><span>操作</span></div>
            <div v-for="row in historyRows" :key="`${row.task.id}-${row.id ?? row.versionName ?? row.name}`" class="table-row">
              <strong>{{ row.product ?? row.task.product }}</strong>
              <span>{{ typeConfig[row.type ?? row.task.type].label }}</span>
              <span>{{ row.versionName ?? row.name }}</span>
              <span>{{ row.count }} 张 / {{ row.statusLabel ?? row.status }}</span>
              <span class="row-actions">
                <button v-if="canDownloadVersion(row)" type="button" @click="downloadVersion(row)">下载</button>
                <button v-else type="button" @click="editTask(row.task)">查看</button>
                <button type="button" @click="copyTask(row.task)">复制任务</button>
              </span>
            </div>
            <div v-if="!historyRows.length" class="table-empty">暂无可下载历史，完成生成后会自动归档到这里。</div>
          </div>
        </article>
      </section>

      <section v-else-if="activeView === 'assets'" class="page-grid">
        <article class="panel span-3">
          <div class="panel-head">
            <div><h2>素材库</h2><p>商品图、参考图和生成结果统一归档，下一次任务可以直接复用。</p></div>
            <button class="primary-btn" type="button" @click="showToast('已打开上传素材流程')">上传素材</button>
          </div>
          <div class="card-grid">
            <article v-for="asset in assets" :key="asset.name" class="info-card">
              <b>{{ asset.name }}</b>
              <strong>{{ asset.count }}</strong>
              <p>{{ asset.desc }}</p>
            </article>
          </div>
        </article>
      </section>

      <section v-else-if="activeView === 'templates'" class="page-grid">
        <article class="panel span-3">
          <div class="panel-head">
            <div><h2>模板库</h2><p>模板沉淀风格、构图、默认参数和质检规则，不是固定图片。</p></div>
            <button class="primary-btn" type="button" @click="showToast('已模拟新建模板')">新建模板</button>
          </div>
          <div class="card-grid">
            <article v-for="template in templates" :key="template.name" class="info-card">
              <span>{{ template.type }}</span>
              <b>{{ template.name }}</b>
              <p>{{ template.desc }}</p>
              <button class="secondary-btn" type="button" @click="useTemplate(template)">使用模板</button>
            </article>
          </div>
        </article>
      </section>

      <section v-else class="page-grid">
        <article class="panel">
          <div class="panel-head"><h2>运行状态</h2></div>
          <div class="settings-list">
            <div><span>当前模式</span><b>{{ account.mode }}</b></div>
            <div><span>方案生成 Key</span><b>OPENAI_API_KEY / DASHSCOPE_API_KEY</b></div>
            <div><span>图片生成 Key</span><b>OPENAI_IMAGE_API_KEY / FAL / Replicate</b></div>
            <div><span>素材存储</span><b>本地 / S3 / OSS / MinIO</b></div>
          </div>
        </article>
        <article class="panel span-2">
          <div class="panel-head"><h2>开源部署建议</h2></div>
          <div class="card-grid">
            <div class="info-card"><b>前端</b><p>Vue + Vite，可静态部署。</p></div>
            <div class="info-card"><b>后端</b><p>Python API，mock/real CrewAI 模式可切换。</p></div>
            <div class="info-card"><b>安全</b><p>所有模型 Key 只放后端环境变量，不暴露到前端。</p></div>
          </div>
        </article>
      </section>
    </main>
  </div>
</template>
