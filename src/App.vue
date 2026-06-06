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
const editorSteps = [
  { key: "input", label: "输入信息" },
  { key: "brief", label: "Agent 方案" },
  { key: "generate", label: "生成质检" },
  { key: "versions", label: "版本下载" },
];
const fallbackImageProviderOptions = [
  {
    value: "bailian",
    label: "阿里云百炼 Qwen Image",
    env: "DASHSCOPE_API_KEY",
    endpoint: "https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation",
    note: "适合中文电商主图、详情图文案和百炼官方 Qwen-Image 同步生成。",
    models: ["qwen-image-2.0-pro", "qwen-image-2.0", "qwen-image-max", "qwen-image-plus", "qwen-image"],
  },
  {
    value: "gloopapi",
    label: "GloopAPI Qwen Image",
    env: "GLOOPAPI_API_KEY",
    endpoint: "https://gloopapi.com/v1/images/generations",
    note: "OpenAI-compatible Images API，可作为百炼官方接口之外的备用 Provider。",
    models: ["qwen-image-2.0-pro", "qwen-image"],
  },
  {
    value: "demo",
    label: "演示图片 Provider",
    env: "无需 API Key",
    endpoint: "local://demo-gallery",
    note: "用于录屏演示和功能走查，不访问外部模型，也不消耗额度。",
    models: ["demo-gallery"],
  },
];
const fallbackLlmProviderOptions = [
  {
    value: "gloopapi",
    label: "GloopAPI qwen-plus",
    env: "GLOOPAPI_LLM_API_KEY",
    endpoint: "https://gloopapi.com/v1/chat/completions",
    note: "用于 Agent 方案、提示词和质检文本生成。",
    models: ["qwen-plus"],
  },
];
const qualityOptions = ["low", "medium", "high", "auto"];

const account = reactive({
  mode: "production",
  plan: "开源本地版",
  quota: 18,
  points: 500,
  apiStatus: "未配置真实出图 Key",
});

const modelSettings = reactive({
  mode: "real",
  provider: "bailian",
  model: "qwen-image-2.0-pro",
  quality: "medium",
  endpoint: "",
  timeoutSeconds: 120,
  apiKey: "",
  maskedKey: "",
});

const llmSettings = reactive({
  provider: "gloopapi",
  model: "qwen-plus",
  endpoint: "https://gloopapi.com/v1/chat/completions",
  apiKey: "",
  maskedKey: "",
});

const activeView = ref("home");
const editorTaskId = ref("");
const toast = ref("");
const isPlanning = ref(false);
const isGenerating = ref(false);
const isLoading = ref(false);
const isSavingSettings = ref(false);
const imageKeyConfigured = ref(false);
const llmKeyConfigured = ref(false);
const currentPlan = ref(null);
const currentBrief = ref(null);
const typeApiMap = { main: "hero", detail: "detail", clone: "replica" };
const apiTypeMap = { hero: "main", detail: "detail", replica: "clone" };
const openSelect = ref("");
const taskCenterOpen = ref(false);
const taskCenterFilter = ref("active");
const expandedTaskIds = reactive(new Set());
const bootstrapNav = ref([]);
const loadedHistory = ref([]);
const loadedAgentRuns = ref([]);
const imagePreview = ref(null);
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
const providerCatalog = ref([]);
const llmProviderCatalog = ref([]);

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
const flowGuide = computed(() => {
  const type = editingTask.value?.type ?? currentType.value;
  const guides = {
    main: {
      title: "HeroImageFlow 主图流程",
      desc: "少字段、快确认，重点检查主体清晰和缩略图可读性。",
      steps: ["商品洞察", "平台规则", "主图策略", "候选图生成", "缩略图质检"],
    },
    detail: {
      title: "DetailImageFlow 详情图流程",
      desc: "先拆 Storyboard，再按模块出图，最后组装成长图。",
      steps: ["商品洞察", "详情分镜", "模块 Prompt", "模块出图", "长图组装"],
    },
    clone: {
      title: "ReplicaImageFlow 复刻流程",
      desc: "只学习参考图构图、光感和版式，输出低相似安全改写。",
      steps: ["商品洞察", "参考分析", "风险规避", "安全改写", "复刻质检"],
    },
  };
  return guides[type] ?? guides.main;
});
const imageProviderOptions = computed(() => (providerCatalog.value.length ? providerCatalog.value : fallbackImageProviderOptions));
const selectedProvider = computed(() => imageProviderOptions.value.find((provider) => provider.value === modelSettings.provider) ?? imageProviderOptions.value[0]);
const currentModelOptions = computed(() => (selectedProvider.value.models?.length ? selectedProvider.value.models : fallbackImageProviderOptions[0].models));
const llmProviderOptions = computed(() => (llmProviderCatalog.value.length ? llmProviderCatalog.value : fallbackLlmProviderOptions));
const selectedLlmProvider = computed(() => llmProviderOptions.value.find((provider) => provider.value === llmSettings.provider) ?? llmProviderOptions.value[0]);
const currentLlmModelOptions = computed(() => (selectedLlmProvider.value.models?.length ? selectedLlmProvider.value.models : fallbackLlmProviderOptions[0].models));
const connectionState = computed(() => {
  if (!hasApiBase()) return { tone: "danger", title: "未连接后端", desc: "生产出图需要后端 API 可用。" };
  if (imageKeyConfigured.value) return { tone: "ok", title: "Key 已由后端识别", desc: `${selectedProvider.value.label} 可进入真实生成链路。` };
  return { tone: "danger", title: "生产模型未就绪", desc: `请配置 ${selectedProvider.value.env}，否则生成会失败。` };
});
const llmConnectionState = computed(() => {
  if (!hasApiBase()) return { tone: "danger", title: "未连接后端", desc: "Agent LLM 需要后端 API 可用。" };
  if (llmKeyConfigured.value) return { tone: "ok", title: "LLM Key 已配置", desc: `${selectedLlmProvider.value.label} 可用于 Agent 方案生成。` };
  return { tone: "warn", title: "LLM Key 待配置", desc: `请单独配置 ${selectedLlmProvider.value.env}，不要复用图片生成 Key。` };
});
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
  running: tasks.filter((task) => task.status === "generating").length,
}));
const recentTasks = computed(() => tasks.slice(0, 5));
const taskCenterSourceItems = computed(() => {
  const latestRunsByTask = new Map();
  for (const run of loadedAgentRuns.value) {
    const key = run.taskId || run.id;
    if (!latestRunsByTask.has(key)) latestRunsByTask.set(key, run);
  }
  const runItems = [...latestRunsByTask.values()];
  const runTaskIds = new Set(runItems.map((run) => run.taskId).filter(Boolean));
  const localTasks = tasks.filter((task) => !runTaskIds.has(task.id));
  return [...runItems, ...localTasks];
});
const taskCenterCounts = computed(() => ({
  active: taskCenterSourceItems.value.filter((task) => task.status === "generating").length,
  pending: taskCenterSourceItems.value.filter((task) => ["draft", "planning"].includes(task.status)).length,
  completed: taskCenterSourceItems.value.filter((task) => ["completed", "failed"].includes(task.status)).length,
}));
const taskCenterFilters = computed(() => [
  { key: "active", label: "执行中", count: taskCenterCounts.value.active },
  { key: "pending", label: "待处理", count: taskCenterCounts.value.pending },
  { key: "completed", label: "完成/失败", count: taskCenterCounts.value.completed },
]);
const taskCenterTasks = computed(() =>
  taskCenterSourceItems.value.filter((task) => {
    if (taskCenterFilter.value === "active") return task.status === "generating";
    if (taskCenterFilter.value === "pending") return ["draft", "planning"].includes(task.status);
    return ["completed", "failed"].includes(task.status);
  })
);
const taskCenterSummary = computed(() => {
  const active = taskCenterCounts.value.active;
  if (active) return `${active} 个 Agent 任务正在运行`;
  if (taskCenterCounts.value.pending) {
    const hasPlanning = taskCenterSourceItems.value.some((task) => task.status === "planning");
    return `${taskCenterCounts.value.pending} 个任务等待${hasPlanning ? "确认方案" : "生成方案"}`;
  }
  return `${taskCenterCounts.value.completed} 个任务已有执行记录`;
});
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

function normalizePlanFromBrief(brief) {
  if (!brief) return null;
  const type = apiTypeMap[brief.task_type] ?? "main";
  const config = typeConfig[type] ?? typeConfig.main;
  return {
    title: `${brief.product_insight?.product_name ?? "商品"}${config.label} Agent 方案`,
    strategy: [
      brief.creative_strategy?.visual_goal,
      brief.creative_strategy?.composition,
      ...(brief.storyboard ? [`详情图 ${brief.storyboard.sections?.length ?? 0} 个模块，目标高度 ${brief.storyboard.canvas?.target_height ?? 0}px`] : []),
      ...(brief.replica_strategy ? ["已生成低相似复刻策略和风险规避规则"] : []),
    ].filter(Boolean),
    checklist: (brief.quality_rules ?? []).map((rule) => rule.label),
    brief_id: brief.id,
  };
}

function stepStatus(task, step) {
  if (!task) return "locked";
  if (step === "input") return "ready";
  if (step === "brief") return task.planReady ? "done" : "ready";
  if (step === "generate") return task.planReady ? (task.status === "completed" ? "done" : "ready") : "locked";
  if (step === "versions") return task.resultCount > 0 ? "done" : "locked";
  return "locked";
}

function agentStatusLabel(status) {
  return { done: "完成", running: "执行中", waiting: "等待", failed: "失败" }[status] ?? status;
}

function agentRunItems(task) {
  if (!task) return [];
  if (task.sourceRun) {
    const steps = task.agentSteps?.length ? task.agentSteps : ["AgentRun"];
    return steps.map((step, index) => ({
      agent: step,
      title: step,
      status: task.status === "failed" ? "failed" : task.status === "completed" ? "done" : index === steps.length - 1 ? "running" : "done",
      summary: index === 0 ? task.runSummary : `${step} 已进入本次任务记录。`,
      meta: `${task.product} · ${task.updatedAt}`,
    }));
  }
  const isCurrentTask = task.id === editingTask.value?.id;
  const taskBrief = isCurrentTask ? currentBrief.value : null;
  const taskPlan = isCurrentTask ? currentPlan.value : null;
  const hasBrief = Boolean(taskBrief || taskPlan?.brief_id || task.briefId || task.planReady);
  const hasResults = Number(task.resultCount || 0) > 0;
  const failed = task.status === "failed";
  const brief = taskBrief;
  const insight = brief?.product_insight;
  const platform = brief?.platform_rules;
  const strategy = brief?.creative_strategy;
  const scenes = brief?.scenes ?? [];
  const storyboard = brief?.storyboard;
  const qa = task.qualityReport;
  const isReplica = task.type === "clone";
  const items = [
    {
      agent: "ProductInsightAgent",
      title: "商品洞察",
      status: isPlanning.value && isCurrentTask && !hasBrief ? "running" : hasBrief ? "done" : "waiting",
      summary: insight?.visual_subject || `等待分析 ${task.product || "商品"} 的卖点、主体和风险点。`,
      meta: insight?.selling_points?.join(" / ") || task.form.sellingPoints || "上传商品图并填写卖点后开始。",
    },
    {
      agent: "PlatformRuleAgent",
      title: "平台规则",
      status: isPlanning.value && isCurrentTask && !hasBrief ? "running" : hasBrief ? "done" : "waiting",
      summary: platform ? `${platform.platform} 规则已进入 brief。` : `等待判断 ${task.form.platform} 的比例、文字密度和禁用项。`,
      meta: platform?.forbidden?.join(" / ") || "错误 logo / 乱码文字 / 过度夸张表达",
    },
    {
      agent: task.type === "detail" ? "DetailStoryboardAgent" : isReplica ? "ReplicaRiskAgent" : "CreativeStrategyAgent",
      title: task.type === "detail" ? "详情分镜" : isReplica ? "复刻风控" : "视觉策略",
      status: isPlanning.value && isCurrentTask && !hasBrief ? "running" : hasBrief ? "done" : "waiting",
      summary: storyboard
        ? `${storyboard.sections?.length ?? 0} 个模块，目标 ${storyboard.canvas?.width} × ${storyboard.canvas?.target_height}。`
        : brief?.replica_strategy
          ? "已生成低相似复刻策略和风险规避项。"
          : strategy?.visual_goal || "等待生成构图、风格和文案层级。",
      meta: strategy?.composition || brief?.replica_strategy?.risk_elements?.join(" / ") || "确认方案后进入出图。",
    },
    {
      agent: "PromptEngineerAgent",
      title: "Prompt 生产",
      status: hasBrief ? "done" : "waiting",
      summary: scenes.length ? `已生成 ${scenes.length} 条 scene prompt。` : "等待把 Agent 方案转成模型可执行 prompt。",
      meta: scenes[0]?.prompt ? `${scenes[0].prompt.slice(0, 54)}...` : "每张图或详情模块会有独立 prompt。",
    },
    {
      agent: "ImageGenerationAgent",
      title: "图片生成",
      status: failed ? "failed" : isGenerating.value && isCurrentTask ? "running" : hasResults ? "done" : hasBrief ? "waiting" : "waiting",
      summary: isGenerating.value && isCurrentTask ? `正在调用${visibleGenerationProviderLabel()}生成结果。` : hasResults ? `已生成 ${task.resultCount} 个结果。` : "等待用户确认方案后开始出图。",
      meta: task.longImageUrl ? "详情长图 manifest 已生成。" : task.coverUrl || "生产失败会直接显示上游错误，不使用本地回退。",
    },
    {
      agent: "ImageQAAgent",
      title: "质检复核",
      status: failed ? "failed" : qa ? (qa.status === "failed" ? "failed" : "done") : hasResults ? "running" : "waiting",
      summary: qa ? `质检状态：${qaLabel(qa)}` : "等待生成后记录质检规则和复核状态。",
      meta: qa?.notes || "主体完整、文字可读、平台规则、长图尺寸。",
    },
    {
      agent: "VersionAgent",
      title: "版本归档",
      status: hasResults ? "done" : "waiting",
      summary: hasResults ? `${task.version} 已进入版本历史。` : "生成完成后自动归档，可下载和复制任务。",
      meta: task.downloadUrl || "结果会进入历史页。",
    },
  ];
  return items;
}

function taskCenterProgress(task) {
  const items = agentRunItems(task);
  const done = items.filter((item) => item.status === "done").length;
  const running = items.filter((item) => item.status === "running").length;
  const failed = items.filter((item) => item.status === "failed").length;
  return { done, running, failed, total: items.length };
}

function taskCenterProgressText(task) {
  const progress = taskCenterProgress(task);
  if (progress.failed) return `${progress.done}/${progress.total} · ${progress.failed} 个失败`;
  if (progress.running) return `${progress.done}/${progress.total} · 执行中`;
  return `${progress.done}/${progress.total}`;
}

function taskCenterTaskTitle(task) {
  return task?.title || "未命名任务";
}

function taskCenterTaskMeta(task) {
  const typeLabel = typeConfig[task?.type]?.label ?? "任务";
  return `${typeLabel} · ${task?.product || "未命名商品"} · ${task?.updatedAt || "刚刚"}`;
}

function openTaskCenter(task = editingTask.value) {
  taskCenterOpen.value = true;
  if (task?.id) {
    taskCenterFilter.value = task.status === "generating" ? "active" : ["draft", "planning"].includes(task.status) ? "pending" : "completed";
    expandedTaskIds.add(task.id);
  }
}

function closeTaskCenter() {
  taskCenterOpen.value = false;
}

function toggleTaskCenterTask(taskId) {
  if (expandedTaskIds.has(taskId)) expandedTaskIds.delete(taskId);
  else expandedTaskIds.add(taskId);
}

function isTaskExpanded(taskId) {
  return expandedTaskIds.has(taskId);
}

function openTaskFromCenter(task) {
  const target = task?.sourceRun ? tasks.find((item) => item.id === task.taskId) : task;
  if (!target) {
    showToast("该运行记录还没有可打开的本地任务");
    return;
  }
  editTask(target);
  closeTaskCenter();
}

function qaLabel(report) {
  if (!report) return "待质检";
  return { passed: "通过", failed: "未通过", pending_review: "待复核" }[report.status] ?? report.status;
}

function qaTone(report) {
  if (!report) return "pending";
  if (report.status === "passed") return "ok";
  if (report.status === "failed") return "danger";
  return "warning";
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
    productCount: apiTask.product_images?.length ?? apiTask.productImages?.length ?? apiTask.asset_ids?.length ?? apiTask.productCount ?? 0,
    referenceCount: apiTask.reference_images?.length ?? apiTask.referenceImages?.length ?? apiTask.referenceCount ?? 0,
    productImages: apiTask.product_images ?? apiTask.productImages ?? [],
    referenceImages: apiTask.reference_images ?? apiTask.referenceImages ?? [],
    downloadUrl: apiTask.download_url,
    coverUrl: apiTask.cover_url,
    results: latest?.results ?? [],
    qualityReport: latest?.quality_report ?? apiTask.qualityReport ?? null,
    longImage: latest?.long_image ?? apiTask.longImage ?? null,
    longImageUrl: latest?.long_image_url ?? apiTask.longImageUrl ?? "",
    briefId: latest?.brief_id ?? apiTask.latest_brief_id ?? "",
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
  const briefSellingPoints = currentBrief.value?.product_insight?.selling_points;
  const fallbackProductInfo = Array.isArray(briefSellingPoints) ? briefSellingPoints.join("\n") : "";
  return {
    task_id: task.id?.startsWith("task-") ? task.id : undefined,
    task_type: typeApiMap[task.type],
    task_kind: editingConfig.value.label,
    title: task.title,
    product_name: task.product,
    product_info: task.form.sellingPoints || fallbackProductInfo,
    category: task.form.category,
    audience: task.form.audience,
    design_prompt: task.form.designPrompt,
    platform: task.form.platform,
    ratio: task.form.ratio,
    image_count: task.form.count,
    language: "中文",
    model: "IMG-2",
    template_id: task.templateId ?? "",
    brief_id: currentBrief.value?.id ?? currentPlan.value?.brief_id ?? task.briefId ?? "",
    product_images: (task.productImages ?? []).map((image) => ({
      id: image.id,
      name: image.name,
      url: image.url,
      size: image.size ?? 0,
    })),
    reference_images: (task.referenceImages ?? []).map((image) => ({
      id: image.id,
      name: image.name,
      url: image.url,
      size: image.size ?? 0,
    })),
  };
}

function applyImageProviderSettings(settings = {}) {
  const imageProvider = settings.image_provider ?? {};
  const generation = settings.generation ?? {};
  if (settings.image_provider) {
    modelSettings.mode = "real";
    modelSettings.provider = imageProvider.provider ?? "bailian";
    modelSettings.model = imageProvider.model ?? generation.default_model ?? modelSettings.model;
    modelSettings.quality = imageProvider.quality ?? modelSettings.quality;
    modelSettings.endpoint = imageProvider.endpoint ?? selectedProvider.value.endpoint ?? modelSettings.endpoint;
    modelSettings.timeoutSeconds = Number(imageProvider.timeout_seconds ?? modelSettings.timeoutSeconds);
    modelSettings.maskedKey = imageProvider.masked_key ?? "";
    modelSettings.apiKey = "";
    if (typeof imageProvider.key_configured === "boolean") imageKeyConfigured.value = imageProvider.key_configured;
  } else if (generation.default_model && currentModelOptions.value.includes(generation.default_model)) {
    modelSettings.model = generation.default_model;
  }
  ensureModelMatchesProvider();
}

function ensureModelMatchesProvider() {
  if (!currentModelOptions.value.includes(modelSettings.model)) {
    modelSettings.model = currentModelOptions.value[0];
  }
  if (!modelSettings.endpoint && selectedProvider.value.endpoint) {
    modelSettings.endpoint = selectedProvider.value.endpoint;
  }
}

function applyLlmProviderSettings(settings = {}, runtime = {}) {
  const llmProvider = settings.llm_provider ?? runtime.llm_provider ?? null;
  if (llmProvider) {
    llmSettings.provider = llmProvider.provider ?? llmSettings.provider;
    llmSettings.model = llmProvider.model ?? llmSettings.model;
    llmSettings.endpoint = llmProvider.endpoint ?? selectedLlmProvider.value.endpoint ?? llmSettings.endpoint;
    llmSettings.maskedKey = llmProvider.masked_key ?? "";
    llmSettings.apiKey = "";
    if (typeof llmProvider.key_configured === "boolean") llmKeyConfigured.value = llmProvider.key_configured;
  } else if (typeof runtime.llm_key_configured === "boolean") {
    llmKeyConfigured.value = runtime.llm_key_configured;
  }
  ensureLlmModelMatchesProvider();
}

function ensureLlmModelMatchesProvider() {
  if (!currentLlmModelOptions.value.includes(llmSettings.model)) {
    llmSettings.model = currentLlmModelOptions.value[0];
  }
  if (!llmSettings.endpoint && selectedLlmProvider.value.endpoint) {
    llmSettings.endpoint = selectedLlmProvider.value.endpoint;
  }
}

function chooseProvider(provider) {
  modelSettings.provider = provider.value;
  modelSettings.endpoint = provider.endpoint;
  modelSettings.maskedKey = provider.maskedKey ?? "";
  modelSettings.apiKey = "";
  imageKeyConfigured.value = Boolean(provider.keyConfigured);
  ensureModelMatchesProvider();
}

function chooseLlmProvider(provider) {
  llmSettings.provider = provider.value;
  llmSettings.endpoint = provider.endpoint;
  llmSettings.maskedKey = provider.maskedKey ?? "";
  llmSettings.apiKey = "";
  llmKeyConfigured.value = Boolean(provider.keyConfigured);
  ensureLlmModelMatchesProvider();
}

function settingsPayload() {
  const imageApiKey = modelSettings.apiKey.trim();
  const llmApiKey = llmSettings.apiKey.trim();
  return {
    generation: {
      default_model: modelSettings.model,
    },
    image_provider: {
      provider: modelSettings.provider,
      model: modelSettings.model,
      quality: modelSettings.quality,
      endpoint: modelSettings.endpoint,
      timeout_seconds: Number(modelSettings.timeoutSeconds) || 120,
      ...(imageApiKey ? { api_key: imageApiKey } : {}),
    },
    llm_provider: {
      provider: llmSettings.provider,
      model: llmSettings.model,
      endpoint: llmSettings.endpoint,
      ...(llmApiKey && llmApiKey !== imageApiKey ? { api_key: llmApiKey } : {}),
    },
  };
}

function clearProviderKey() {
  modelSettings.apiKey = "";
  modelSettings.maskedKey = "";
  imageKeyConfigured.value = false;
  if (!hasApiBase()) {
    showToast("未连接后端，无法清除已保存 Key");
    return;
  }
  patchApi("/api/settings", {
    image_provider: {
      provider: modelSettings.provider,
      clear_api_key: true,
    },
  })
    .then((settings) => {
      providerCatalog.value = normalizeProviderCatalog(settings?.image_providers ?? []);
      applyImageProviderSettings(settings);
      showToast("已清除当前 Provider 的 Key");
    })
    .catch(() => {
      showToast("清除失败，请检查 API 服务");
    });
}

function clearLlmProviderKey() {
  llmSettings.apiKey = "";
  llmSettings.maskedKey = "";
  llmKeyConfigured.value = false;
  if (!hasApiBase()) {
    showToast("未连接后端，无法清除已保存 LLM Key");
    return;
  }
  patchApi("/api/settings", {
    llm_provider: {
      provider: llmSettings.provider,
      clear_api_key: true,
    },
  })
    .then((settings) => {
      llmProviderCatalog.value = normalizeProviderCatalog(settings?.llm_providers ?? []);
      applyLlmProviderSettings(settings);
      showToast("已清除当前 LLM Provider Key");
    })
    .catch(() => {
      showToast("LLM Key 清除失败，请检查 API 服务");
    });
}

function apiTaskPayload(task) {
  const payload = taskPayload(task);
  delete payload.task_id;
  delete payload.brief_id;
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

function normalizeProviderCatalog(items) {
  if (!items?.length) return [];
  return items.map((item) => ({
    value: item.id ?? item.provider ?? item.value,
    label: item.label ?? item.provider_label ?? item.provider ?? item.id,
    env: Array.isArray(item.env_keys) ? item.env_keys.join(" / ") : item.env ?? "",
    endpoint: item.endpoint ?? "",
    note: item.best_for ?? item.note ?? item.status ?? "模型 provider。",
    models: item.models ?? item.available_models ?? (item.model ? [item.model] : []),
    keyConfigured: Boolean(item.key_configured),
    maskedKey: item.masked_key ?? "",
  }));
}

function normalizeAgentRuns(items) {
  return (items ?? []).map((item) => {
    const type = apiTypeMap[item.task_type] ?? "main";
    const config = typeConfig[type] ?? typeConfig.main;
    return {
      id: item.id,
      sourceRun: true,
      sourceId: item.source_id,
      runType: item.run_type,
      taskId: item.task_id,
      briefId: item.brief_id,
      versionId: item.version_id,
      type,
      product: item.product_name || "未命名商品",
      title: item.task_title || `${item.product_name || "未命名商品"}${config.label}任务`,
      status: item.status || "planning",
      updatedAt: formatTime(item.created_at),
      runSummary: item.summary || "Agent 已记录本次运行摘要。",
      agentSteps: item.agents ?? [],
      resultCount: Number(item.agent_count ?? 0),
      downloadUrl: item.download_url ?? "",
      version: item.version ? versionName(item, config.moduleOptions[0]) : "Agent Run",
    };
  });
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
      label: result.label ?? result.labels?.join(" / ") ?? `${typeConfig[task.type].label} ${index + 1}`,
      prompt: result.prompt ?? "",
      qaStatus: result.qa_status ?? "",
      sceneId: result.scene_id ?? "",
      loading: Boolean(result.loading),
    }));
  }
  return Array.from({ length: task?.resultCount ?? 0 }, (_, index) => ({
    id: `${task.id}-result-${index}`,
    url: "",
    label: `${typeConfig[task.type].label} ${index + 1}`,
    loading: true,
  }));
}

function visibleGenerationProviderLabel() {
  return modelSettings.provider === "demo" ? "图片生成服务" : selectedProvider.value.label;
}

function cleanResultTitle(task, index) {
  return `${task?.product || "商品"} 方案 ${index + 1}`;
}

function expectedResultCount(task) {
  if (!task) return 0;
  return task.type === "detail" ? 5 : task.form.count;
}

function sleep(ms) {
  return new Promise((resolve) => {
    window.setTimeout(resolve, ms);
  });
}

async function ensureMinimumDuration(startedAt, minimumMs) {
  const remaining = minimumMs - (Date.now() - startedAt);
  if (remaining > 0) await sleep(remaining);
}

function createPendingResults(task, count) {
  return Array.from({ length: count }, (_, index) => ({
    id: `${task.id}-pending-${Date.now()}-${index}`,
    url: "",
    label: `方案 ${index + 1}`,
    loading: true,
  }));
}

async function revealGeneratedResults(task, results) {
  const cleanResults = results.length ? results : [];
  const count = cleanResults.length || task.resultCount || task.form.count;
  task.resultCount = count;
  task.results = createPendingResults(task, count);
  await sleep(modelSettings.provider === "demo" ? 1200 : 720);
  for (let index = 0; index < cleanResults.length; index += 1) {
    await sleep(modelSettings.provider === "demo" ? (index === 0 ? 900 : 1450) : (index === 0 ? 520 : 900));
    task.results.splice(index, 1, {
      ...cleanResults[index],
      id: cleanResults[index].id ?? `${task.id}-result-${index}`,
      label: `方案 ${index + 1}`,
      loading: false,
    });
  }
}

function openImagePreview(item, task, index) {
  if (!item?.url) return;
  imagePreview.value = {
    url: item.url,
    title: cleanResultTitle(task, index),
  };
}

function closeImagePreview() {
  imagePreview.value = null;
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

function modelStatusMessage(prefix = "") {
  if (imageKeyConfigured.value && llmKeyConfigured.value) return `${prefix}生产模型与 LLM Key 已配置`;
  if (imageKeyConfigured.value) return `${prefix}图片模型 Key 已配置，LLM Key 待配置`;
  if (llmKeyConfigured.value) return `${prefix}LLM Key 已配置，图片模型 Key 待配置`;
  return `${prefix}等待配置模型 Key`;
}

function generationErrorMessage(error) {
  if (error?.code === "provider_rate_limited" || error?.status === 429 || String(error?.detail ?? error?.message ?? "").includes("HTTP 429")) {
    return {
      status: "图片模型请求过快，已触发限流。请稍后重试，或降低生成张数后再试。",
      toast: "图片模型限流，请稍后重试",
      detail: String(error?.detail ?? error?.message ?? ""),
    };
  }
  const message = String(error?.message ?? "生产模型生成失败");
  return {
    status: message,
    toast: message.length > 42 ? `${message.slice(0, 42)}...` : message,
    detail: String(error?.detail ?? ""),
  };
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

async function syncEditingTaskFromBrief(brief) {
  const taskId = brief?.task_id;
  if (!taskId) return;
  const current = editingTask.value;
  try {
    const apiTask = await getApi(`/api/tasks/${taskId}`);
    const normalized = normalizeTask(apiTask);
    const merged = {
      ...normalized,
      productImages: current?.productImages?.length ? current.productImages : normalized.productImages,
      referenceImages: current?.referenceImages?.length ? current.referenceImages : normalized.referenceImages,
      productCount: current?.productImages?.length ? current.productImages.length : normalized.productCount,
      referenceCount: current?.referenceImages?.length ? current.referenceImages.length : normalized.referenceCount,
    };
    const oldIndex = tasks.findIndex((item) => item.id === current?.id);
    const nextIndex = tasks.findIndex((item) => item.id === taskId);
    if (nextIndex >= 0) tasks.splice(nextIndex, 1, merged);
    else if (oldIndex >= 0) tasks.splice(oldIndex, 1, merged);
    else tasks.unshift(merged);
    if (oldIndex >= 0 && oldIndex !== nextIndex) {
      const duplicateIndex = tasks.findIndex((item) => item.id === current?.id);
      if (duplicateIndex >= 0) tasks.splice(duplicateIndex, 1);
    }
    editorTaskId.value = taskId;
    activeView.value = merged.type;
  } catch {
    if (current) {
      current.id = taskId;
      editorTaskId.value = taskId;
    }
  }
}

async function loadInitialData() {
  if (!hasApiBase()) {
    account.mode = "production";
    account.apiStatus = "未连接后端 API";
    return;
  }

  isLoading.value = true;
  try {
    const [bootstrap, taskData, historyData, assetData, templateData, settingsData, agentRunData] = await Promise.all([
      getApi("/api/bootstrap"),
      getApi("/api/tasks"),
      getApi("/api/history"),
      getApi("/api/assets"),
      getApi("/api/templates"),
      getApi("/api/settings"),
      getApi("/api/agent-task-runs?limit=30"),
    ]);

    bootstrapNav.value = bootstrap?.navigation ?? [];
    replaceTasks((taskData?.items ?? []).map(normalizeTask));
    loadedHistory.value = normalizeHistory(historyData?.items ?? []);
    loadedAgentRuns.value = normalizeAgentRuns(agentRunData?.items ?? bootstrap?.agent_task_runs?.items ?? []);
    assets.value = normalizeAssets(assetData?.items ?? []);
    templates.value = normalizeTemplates(templateData?.items ?? []);
    providerCatalog.value = normalizeProviderCatalog(settingsData?.image_providers ?? bootstrap?.runtime?.image_providers ?? []);
    llmProviderCatalog.value = normalizeProviderCatalog(settingsData?.llm_providers ?? bootstrap?.runtime?.llm_providers ?? []);

    const runtime = bootstrap?.runtime ?? {};
    const settings = settingsData ?? bootstrap?.settings ?? {};
    applyImageProviderSettings(settings);
    applyLlmProviderSettings(settings, runtime);
    imageKeyConfigured.value = Boolean(runtime.image_provider?.key_configured ?? runtime.image_key_configured);
    account.mode = modelSettings.mode ?? runtime.mode ?? "api";
    account.plan = settings.workspace?.name ?? "开源本地版";
    account.quota = Number(settings.generation?.image_count ?? account.quota);
    account.apiStatus = `API 已连接，${modelStatusMessage()}`;
  } catch {
    account.mode = "production";
    imageKeyConfigured.value = false;
    llmKeyConfigured.value = false;
    account.apiStatus = "API 不可用，无法生产出图";
    bootstrapNav.value = [];
    providerCatalog.value = [];
    llmProviderCatalog.value = [];
    replaceTasks(JSON.parse(JSON.stringify(fallbackTasks)));
    loadedHistory.value = [];
    loadedAgentRuns.value = [];
    assets.value = JSON.parse(JSON.stringify(fallbackAssets));
    templates.value = JSON.parse(JSON.stringify(fallbackTemplates));
    showToast("API 不可用，请先启动后端服务");
  } finally {
    isLoading.value = false;
  }
}

async function saveModelSettings() {
  account.mode = modelSettings.mode;
  if (!hasApiBase()) {
    showToast("未配置 VITE_API_BASE_URL，设置仅保留在当前页面");
    account.apiStatus = "未连接后端，设置未持久化";
    return;
  }

  isSavingSettings.value = true;
  try {
    const settings = await patchApi("/api/settings", settingsPayload());
    providerCatalog.value = normalizeProviderCatalog(settings?.image_providers ?? []);
    llmProviderCatalog.value = normalizeProviderCatalog(settings?.llm_providers ?? []);
    applyImageProviderSettings(settings);
    applyLlmProviderSettings(settings);
    if (!settings?.llm_provider && llmSettings.apiKey.trim()) {
      llmKeyConfigured.value = true;
      llmSettings.maskedKey = "已提交，等待后端回显";
      llmSettings.apiKey = "";
    }
    account.mode = modelSettings.mode;
    account.apiStatus = modelStatusMessage("模型设置已保存，");
    showToast("模型连接配置已保存");
  } catch {
    account.apiStatus = "模型设置保存失败";
    showToast("保存失败，请检查 API 服务");
  } finally {
    isSavingSettings.value = false;
  }
}

async function refreshTaskData() {
  if (!hasApiBase()) return;
  try {
    const [taskData, historyData, agentRunData] = await Promise.all([getApi("/api/tasks"), getApi("/api/history"), getApi("/api/agent-task-runs?limit=30")]);
    replaceTasks((taskData?.items ?? []).map(normalizeTask).map(withLocalImagePreviews));
    loadedHistory.value = normalizeHistory(historyData?.items ?? []);
    loadedAgentRuns.value = normalizeAgentRuns(agentRunData?.items ?? []);
  } catch {
    account.apiStatus = "API 同步失败，继续使用本地状态";
  }
}

function setView(view) {
  activeView.value = view;
  editorTaskId.value = "";
  currentPlan.value = null;
  currentBrief.value = null;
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
  currentBrief.value = null;
  await saveTask(task, { silent: true });
}

function editTask(task) {
  activeView.value = task.type;
  editorTaskId.value = task.id;
  currentPlan.value = null;
  currentBrief.value = null;
}

function fileToDataUrl(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result || ""));
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });
}

async function updateUpload(event, field) {
  const files = Array.from(event.target.files ?? []);
  if (!editingTask.value) return;
  const imageField = imageFieldFromCount(field);
  const limit = uploadLimit(field);
  const currentImages = editingTask.value[imageField] ?? [];
  const remainingSlots = Math.max(0, limit - currentImages.length);
  const nextImages = await Promise.all(
    files.slice(0, remainingSlots).map(async (file, index) => ({
      id: `${field}-${Date.now()}-${currentImages.length + index}`,
      name: file.name,
      url: await fileToDataUrl(file),
      size: file.size,
    }))
  );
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
    if (!options.silent) showToast("未连接后端，草稿未同步");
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
  const planningStartedAt = Date.now();
  isPlanning.value = true;
  await saveTask(editingTask.value, { silent: true });
  if (!editingTask.value) {
    isPlanning.value = false;
    showToast("任务同步失败，请重新打开任务");
    return;
  }
  editingTask.value.status = "planning";
  editingTask.value.planReady = false;
  showToast("正在生成可确认方案");
  currentPlan.value = null;
  currentBrief.value = null;
  if (hasApiBase()) {
    try {
      currentBrief.value = await postApi("/api/generation-briefs", taskPayload(editingTask.value));
      await syncEditingTaskFromBrief(currentBrief.value);
      currentPlan.value = normalizePlanFromBrief(currentBrief.value);
    } catch (error) {
      if (String(error?.message ?? "").includes("404")) {
        try {
          currentPlan.value = await postApi("/api/design-plan", taskPayload(editingTask.value));
        } catch {
          currentPlan.value = null;
          account.apiStatus = "方案 API 不可用";
        }
      } else {
        currentPlan.value = null;
        account.apiStatus = "Agent Brief API 不可用";
      }
    }
  }
  if (!currentPlan.value) {
    isPlanning.value = false;
    editingTask.value.status = "draft";
    showToast("方案生成失败，请检查后端 API");
    return;
  }
  await ensureMinimumDuration(planningStartedAt, modelSettings.provider === "demo" ? 2400 : 1200);
  isPlanning.value = false;
  if (editingTask.value) {
    editingTask.value.status = "planning";
    editingTask.value.planReady = true;
    editingTask.value.briefId = currentBrief.value?.id ?? currentPlan.value?.brief_id ?? editingTask.value.briefId ?? "";
  }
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
  const previousQuota = account.quota;
  account.quota -= 1;
  editingTask.value.status = "generating";
  editingTask.value.resultCount = expectedResultCount(editingTask.value);
  editingTask.value.results = createPendingResults(editingTask.value, editingTask.value.resultCount);
  editingTask.value.qualityReport = null;
  showToast(`已确认方案，开始调用${visibleGenerationProviderLabel()}出图`);
  let resultCount = editingTask.value.resultCount;
  let versionPayload = null;
  if (hasApiBase()) {
    try {
      versionPayload = await postApi("/api/generation-results", taskPayload(editingTask.value));
      resultCount = versionPayload?.results?.length || resultCount;
    } catch (error) {
      const message = generationErrorMessage(error);
      account.apiStatus = message.status;
      isGenerating.value = false;
      editingTask.value.status = "failed";
      editingTask.value.resultCount = 0;
      editingTask.value.results = [];
      account.quota = previousQuota;
      await refreshTaskData();
      showToast(message.toast);
      return;
    }
  } else {
    isGenerating.value = false;
    editingTask.value.status = "failed";
    editingTask.value.resultCount = 0;
    editingTask.value.results = [];
    account.quota = previousQuota;
    showToast("未连接后端 API，无法生产出图");
    return;
  }
  const task = editingTask.value;
  task.resultCount = resultCount;
  await revealGeneratedResults(task, versionPayload?.results ?? []);
  task.status = "completed";
  task.qualityReport = versionPayload?.quality_report ?? null;
  task.longImage = versionPayload?.long_image ?? null;
  task.longImageUrl = versionPayload?.long_image_url ?? "";
  task.briefId = versionPayload?.brief_id ?? task.briefId;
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
  showToast(task.downloadUrl ? `已获取下载地址：${task.downloadUrl}` : `${task.title} 暂无下载包地址`);
}

function downloadVersion(row) {
  if (!canDownloadVersion(row)) {
    showToast("该版本不是可下载结果");
    return;
  }
  showToast(row.downloadUrl ? `已获取下载地址：${row.downloadUrl}` : `${row.task.product} ${row.versionName ?? row.name} 暂无下载包地址`);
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
        <p>生产出图支持阿里云百炼和 GloopAPI，配置对应 Provider Key 后即可生成。</p>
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
        <article class="panel">
          <div class="panel-head"><h2>最近任务</h2></div>
          <div class="recent-list">
            <button v-for="task in recentTasks" :key="task.id" type="button" @click="editTask(task)">
              <b>{{ task.title }}</b>
              <span>{{ statusText(task.status) }} · {{ task.updatedAt }}</span>
            </button>
          </div>
        </article>
        <article class="panel span-2">
          <div class="panel-head"><h2>系统状态</h2></div>
          <div class="readiness-grid">
            <div><span>后端 API</span><b>{{ hasApiBase() ? "已配置" : "未配置" }}</b></div>
            <div><span>图片模型</span><b>{{ imageKeyConfigured ? "已就绪" : "待配置" }}</b></div>
            <div><span>LLM 模型</span><b>{{ llmKeyConfigured ? "已就绪" : "待配置" }}</b></div>
            <div><span>Agent 方案</span><b>{{ account.mode }}</b></div>
          </div>
        </article>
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
            <div class="editor-actions">
              <button class="secondary-btn" type="button" @click="editorTaskId = ''">返回列表</button>
              <button class="secondary-btn" type="button" @click="saveTask()">保存草稿</button>
              <button class="primary-btn" type="button" :disabled="isPlanning" @click="generatePlan">{{ isPlanning ? "生成中" : editingTask.planReady ? "重新生成方案" : "生成设计方案" }}</button>
            </div>
          </div>

          <div class="workflow-status-strip">
            <span v-for="step in editorSteps" :key="step.key" :data-status="stepStatus(editingTask, step.key)">
              {{ step.label }}
            </span>
          </div>

          <article class="flow-guide-card" :data-type="editingTask.type">
            <div>
              <b>{{ flowGuide.title }}</b>
              <p>{{ flowGuide.desc }}</p>
            </div>
            <ol>
              <li v-for="step in flowGuide.steps" :key="step">{{ step }}</li>
            </ol>
          </article>

          <div class="editor-form-stack">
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

          </div>
        </section>

        <aside class="panel result-panel">
          <div class="panel-head">
            <div>
              <h2>方案与结果</h2>
              <p>{{ editingConfig.output }} · {{ statusText(editingTask.status) }}</p>
            </div>
            <button class="secondary-btn" type="button" @click="openTaskCenter(editingTask)">任务中心</button>
          </div>

          <button class="agent-status-card" type="button" @click="openTaskCenter(editingTask)">
            <span>
              <b>Agent 执行详情</b>
              <small>{{ taskCenterProgressText(editingTask) }} · {{ taskCenterSummary }}</small>
            </span>
            <strong>{{ statusText(editingTask.status) }}</strong>
          </button>

          <article v-if="isPlanning" class="analysis-card">
            <div>
              <b>Agent 正在分析商品资料</b>
              <span>正在拆解卖点、平台规则、视觉策略和模型提示词。</span>
            </div>
            <div class="analysis-steps" aria-label="Agent analysis progress">
              <span>商品理解</span>
              <span>平台规则</span>
              <span>创意方案</span>
              <span>Prompt 生成</span>
            </div>
          </article>

          <article v-else class="plan-card">
            <b>{{ plan.title }}</b>
            <ol>
              <li v-for="item in plan.strategy" :key="item">{{ item }}</li>
            </ol>
            <div class="checklist">
              <span v-for="item in plan.checklist" :key="item">{{ item }}</span>
            </div>
            <button class="primary-btn" type="button" :disabled="isGenerating || !editingTask.planReady" @click="confirmGenerate">{{ isGenerating ? "正在生成" : "确认并生成" }}</button>
          </article>

          <div v-if="currentBrief?.storyboard && editingTask.type !== 'detail'" class="storyboard-panel">
            <div class="storyboard-head">
              <b>详情图 Storyboard</b>
              <span>{{ currentBrief.storyboard.canvas?.width }} × {{ currentBrief.storyboard.canvas?.target_height }}</span>
            </div>
            <div class="storyboard-list">
              <article v-for="section in currentBrief.storyboard.sections" :key="section.id">
                <b>{{ section.title }}</b>
                <span>{{ section.height }}px · {{ section.render_mode === "layout_render" ? "程序排版" : "图片生成" }}</span>
                <p>{{ section.goal }}</p>
              </article>
            </div>
          </div>

          <div v-if="currentBrief?.replica_strategy" class="replica-risk-panel">
            <div class="storyboard-head">
              <b>复刻安全策略</b>
              <span>{{ currentBrief.replica_strategy.rewrite_strategy?.similarity_target || "低相似安全版" }}</span>
            </div>
            <div class="risk-grid">
              <article>
                <span>可学习</span>
                <p>{{ currentBrief.replica_strategy.rewrite_strategy?.keep?.join(" / ") }}</p>
              </article>
              <article>
                <span>必须改写</span>
                <p>{{ currentBrief.replica_strategy.rewrite_strategy?.change?.join(" / ") }}</p>
              </article>
              <article class="wide">
                <span>风险元素</span>
                <p>{{ currentBrief.replica_strategy.risk_elements?.join(" / ") }}</p>
              </article>
            </div>
          </div>

          <div class="qa-summary" :data-tone="qaTone(editingTask.qualityReport)">
            <b>质检状态：{{ qaLabel(editingTask.qualityReport) }}</b>
            <p>{{ editingTask.qualityReport?.notes || "生成后会记录 Agent 质检规则和复核状态。" }}</p>
          </div>

          <div v-if="editingTask.resultCount > 0" class="preview-grid" :class="{ detail: editingTask.type === 'detail' }">
            <article v-for="(item, index) in resultItems(editingTask)" :key="item.id" class="result-image" :class="{ loading: item.loading || !item.url }">
              <button
                v-if="item.url"
                class="result-image-button"
                type="button"
                :aria-label="`预览${cleanResultTitle(editingTask, index)}`"
                @click="openImagePreview(item, editingTask, index)"
              >
                <img :src="item.url" :alt="cleanResultTitle(editingTask, index)" />
              </button>
              <div v-else class="result-loading">
                <i aria-hidden="true"></i>
                <b>正在生成图片</b>
                <span>第 {{ index + 1 }} 张候选图</span>
              </div>
              <footer v-if="item.url">
                <b>方案 {{ index + 1 }}</b>
                <span>点击预览</span>
              </footer>
            </article>
          </div>

          <div v-else class="empty-result">
            <b>等待 Agent 方案</b>
            <span>填写商品信息并生成方案后，会进入 Agent 确认步骤。</span>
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
            <button class="primary-btn" type="button" @click="showToast('批量下载功能待接对象存储打包服务')">批量下载</button>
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
            <button class="primary-btn" type="button" @click="showToast('模板创建功能待接后端接口')">新建模板</button>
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
        <article class="panel span-2">
          <div class="panel-head">
            <div>
              <h2>图片模型连接</h2>
              <p>Key 会保存到后端本地配置，接口只回显掩码；生产环境建议改接密钥管理服务。</p>
            </div>
            <button class="primary-btn" type="button" :disabled="isSavingSettings" @click="saveModelSettings">
              {{ isSavingSettings ? "保存中" : "保存配置" }}
            </button>
          </div>

          <div class="connection-banner" :data-tone="connectionState.tone">
            <div>
              <b>{{ connectionState.title }}</b>
              <p>{{ connectionState.desc }}</p>
            </div>
            <span>{{ selectedProvider.label }}</span>
          </div>

          <div class="model-settings-grid">
            <label>
              <span>模型服务商</span>
              <div class="fake-select" :class="{ open: openSelect === 'imageProvider' }">
                <button class="fake-select-trigger" type="button" @click="toggleSelect('imageProvider')">
                  <span>{{ selectedProvider.label }}</span>
                  <b>⌄</b>
                </button>
                <div class="fake-select-menu">
                  <button
                    v-for="provider in imageProviderOptions"
                    :key="provider.value"
                    type="button"
                    :class="{ active: modelSettings.provider === provider.value }"
                    @click="chooseSelect('imageProvider', () => chooseProvider(provider))"
                  >
                    {{ provider.label }}
                  </button>
                </div>
              </div>
              <small>{{ selectedProvider.note }}</small>
            </label>

            <label>
              <span>图片模型</span>
              <div class="fake-select" :class="{ open: openSelect === 'imageModel' }">
                <button class="fake-select-trigger" type="button" @click="toggleSelect('imageModel')">
                  <span>{{ modelSettings.model }}</span>
                  <b>⌄</b>
                </button>
                <div class="fake-select-menu">
                  <button
                    v-for="model in currentModelOptions"
                    :key="model"
                    type="button"
                    :class="{ active: modelSettings.model === model }"
                    @click="chooseSelect('imageModel', () => { modelSettings.model = model })"
                  >
                    {{ model }}
                  </button>
                </div>
              </div>
            </label>

            <label>
              <span>质量档位</span>
              <div class="fake-select" :class="{ open: openSelect === 'quality' }">
                <button class="fake-select-trigger" type="button" @click="toggleSelect('quality')">
                  <span>{{ modelSettings.quality }}</span>
                  <b>⌄</b>
                </button>
                <div class="fake-select-menu">
                  <button
                    v-for="option in qualityOptions"
                    :key="option"
                    type="button"
                    :class="{ active: modelSettings.quality === option }"
                    @click="chooseSelect('quality', () => { modelSettings.quality = option })"
                  >
                    {{ option }}
                  </button>
                </div>
              </div>
            </label>

            <label class="wide">
              <span>接口地址</span>
              <input v-model="modelSettings.endpoint" placeholder="默认使用服务商官方接口，也可填写自定义网关地址" />
            </label>

            <label class="wide">
              <span>API Key</span>
              <input v-model="modelSettings.apiKey" type="password" autocomplete="new-password" :placeholder="modelSettings.maskedKey ? `已保存 ${modelSettings.maskedKey}，留空则不修改` : `请输入 ${selectedProvider.env}`" />
              <small>保存后明文不会回显；后端会优先使用环境变量，其次使用这里保存的 Key。</small>
            </label>

            <label>
              <span>超时时间（秒）</span>
              <input v-model.number="modelSettings.timeoutSeconds" type="number" min="30" max="600" />
            </label>

            <button class="toggle-row danger" type="button" :disabled="!imageKeyConfigured && !modelSettings.maskedKey" @click="clearProviderKey">
              <span>清除当前 Provider Key</span>
              <b>{{ modelSettings.maskedKey || imageKeyConfigured ? "可清除" : "未配置" }}</b>
            </button>
          </div>
        </article>

        <article class="panel span-2">
          <div class="panel-head">
            <div>
              <h2>LLM 模型连接</h2>
              <p>用于 Agent 方案、提示词和质检文本。LLM Key 与图片 Key 分开保存，不互相复用。</p>
            </div>
          </div>

          <div class="connection-banner" :data-tone="llmConnectionState.tone">
            <div>
              <b>{{ llmConnectionState.title }}</b>
              <p>{{ llmConnectionState.desc }}</p>
            </div>
            <span>{{ selectedLlmProvider.label }}</span>
          </div>

          <div class="model-settings-grid">
            <label>
              <span>LLM 服务商</span>
              <div class="fake-select" :class="{ open: openSelect === 'llmProvider' }">
                <button class="fake-select-trigger" type="button" @click="toggleSelect('llmProvider')">
                  <span>{{ selectedLlmProvider.label }}</span>
                  <b>⌄</b>
                </button>
                <div class="fake-select-menu">
                  <button
                    v-for="provider in llmProviderOptions"
                    :key="provider.value"
                    type="button"
                    :class="{ active: llmSettings.provider === provider.value }"
                    @click="chooseSelect('llmProvider', () => chooseLlmProvider(provider))"
                  >
                    {{ provider.label }}
                  </button>
                </div>
              </div>
              <small>{{ selectedLlmProvider.note }}</small>
            </label>

            <label>
              <span>LLM 模型</span>
              <div class="fake-select" :class="{ open: openSelect === 'llmModel' }">
                <button class="fake-select-trigger" type="button" @click="toggleSelect('llmModel')">
                  <span>{{ llmSettings.model }}</span>
                  <b>⌄</b>
                </button>
                <div class="fake-select-menu">
                  <button
                    v-for="model in currentLlmModelOptions"
                    :key="model"
                    type="button"
                    :class="{ active: llmSettings.model === model }"
                    @click="chooseSelect('llmModel', () => { llmSettings.model = model })"
                  >
                    {{ model }}
                  </button>
                </div>
              </div>
            </label>

            <label class="wide">
              <span>LLM 接口地址</span>
              <input v-model="llmSettings.endpoint" placeholder="默认使用 GloopAPI chat completions，也可填写自定义网关地址" />
            </label>

            <label class="wide">
              <span>LLM API Key</span>
              <input v-model="llmSettings.apiKey" type="password" autocomplete="new-password" :placeholder="llmSettings.maskedKey ? `已保存 ${llmSettings.maskedKey}，留空则不修改` : `请输入 ${selectedLlmProvider.env}`" />
              <small>单独保存到 llm_provider；不会读取或复用图片生成 Key。</small>
            </label>

            <button class="toggle-row danger" type="button" :disabled="!llmKeyConfigured && !llmSettings.maskedKey" @click="clearLlmProviderKey">
              <span>清除当前 LLM Provider Key</span>
              <b>{{ llmSettings.maskedKey || llmKeyConfigured ? "可清除" : "未配置" }}</b>
            </button>
          </div>
        </article>

        <article class="panel">
          <div class="panel-head"><h2>Key 配置提示</h2></div>
          <div class="settings-list">
            <div><span>当前 Provider</span><b>{{ selectedProvider.label }}</b></div>
            <div><span>生成 API</span><b>{{ selectedProvider.endpoint }}</b></div>
            <div><span>图片模型</span><b>{{ modelSettings.model }}</b></div>
            <div><span>图片 Key 状态</span><b>{{ imageKeyConfigured ? "已识别" : "未配置" }}</b></div>
            <div><span>失败处理</span><b>直接返回上游错误，不使用本地图片回退</b></div>
            <div><span>图片 Key 环境变量</span><b>{{ selectedProvider.env }}</b></div>
            <div><span>已保存图片 Key</span><b>{{ modelSettings.maskedKey || (imageKeyConfigured ? "由环境变量提供" : "未配置") }}</b></div>
            <div><span>LLM Provider</span><b>{{ selectedLlmProvider.label }}</b></div>
            <div><span>LLM API</span><b>{{ llmSettings.endpoint }}</b></div>
            <div><span>LLM 模型</span><b>{{ llmSettings.model }}</b></div>
            <div><span>LLM Key 状态</span><b>{{ llmKeyConfigured ? "已识别" : "未配置" }}</b></div>
            <div><span>LLM Key 环境变量</span><b>{{ selectedLlmProvider.env }}</b></div>
            <div><span>已保存 LLM Key</span><b>{{ llmSettings.maskedKey || (llmKeyConfigured ? "由环境变量提供" : "未配置") }}</b></div>
            <div><span>连接状态</span><b>{{ connectionState.title }}</b></div>
            <div><span>素材存储</span><b>本地 / S3 / OSS / MinIO</b></div>
          </div>
        </article>

        <article class="panel span-3">
          <div class="panel-head"><h2>开源部署建议</h2></div>
          <div class="card-grid">
            <div class="info-card"><b>前端</b><p>Vue + Vite，可静态部署。</p></div>
            <div class="info-card"><b>后端</b><p>Python API，图片生成可切换阿里云百炼官方接口或 GloopAPI。</p></div>
            <div class="info-card"><b>安全</b><p>所有模型 Key 只放后端环境变量，不暴露到前端。</p></div>
          </div>
        </article>
      </section>
    </main>
  </div>

  <div v-if="imagePreview" class="image-preview-modal" role="dialog" aria-modal="true" @click.self="closeImagePreview">
    <div class="image-preview-dialog">
      <button class="image-preview-close" type="button" aria-label="关闭预览" @click="closeImagePreview">×</button>
      <img :src="imagePreview.url" :alt="imagePreview.title" />
      <div class="image-preview-meta">
        <b>{{ imagePreview.title }}</b>
        <span>生成结果预览</span>
      </div>
    </div>
  </div>

  <section class="task-center-shell" :class="{ open: taskCenterOpen }" aria-label="Agent task center">
    <button class="task-center-bar" type="button" :aria-expanded="taskCenterOpen" @click="openTaskCenter()">
      <span>
        <b>Agent 任务中心</b>
        <small>{{ taskCenterSummary }}</small>
      </span>
      <strong>{{ taskCenterCounts.active }}</strong>
    </button>

    <div v-if="taskCenterOpen" class="task-center-drawer">
      <header class="task-center-head">
        <div>
          <h2>Agent 任务中心</h2>
          <p>集中查看运行、等待和已完成任务的 Agent 步骤。</p>
        </div>
        <button class="task-center-close" type="button" aria-label="关闭任务中心" @click="closeTaskCenter">×</button>
      </header>

      <div class="task-center-tabs" role="tablist" aria-label="任务状态筛选">
        <button
          v-for="filter in taskCenterFilters"
          :key="filter.key"
          type="button"
          :class="{ active: taskCenterFilter === filter.key }"
          @click="taskCenterFilter = filter.key"
        >
          <span>{{ filter.label }}</span>
          <b>{{ filter.count }}</b>
        </button>
      </div>

      <div class="task-center-list">
        <article v-for="task in taskCenterTasks" :key="task.id" class="task-center-item" :data-status="task.status">
          <button class="task-center-item-head" type="button" :aria-expanded="isTaskExpanded(task.id)" @click="toggleTaskCenterTask(task.id)">
            <span>
              <b>{{ taskCenterTaskTitle(task) }}</b>
              <small>{{ taskCenterTaskMeta(task) }}</small>
            </span>
            <em class="status" :data-status="task.status">{{ statusText(task.status) }}</em>
            <strong>{{ taskCenterProgressText(task) }}</strong>
          </button>

          <div v-if="isTaskExpanded(task.id)" class="task-center-detail">
            <article v-for="item in agentRunItems(task)" :key="item.agent" class="agent-run-row" :data-status="item.status">
              <div class="agent-run-dot"></div>
              <div class="agent-run-body">
                <header>
                  <span>{{ item.agent }}</span>
                  <b>{{ agentStatusLabel(item.status) }}</b>
                </header>
                <strong>{{ item.title }}</strong>
                <p>{{ item.summary }}</p>
                <small>{{ item.meta }}</small>
              </div>
            </article>
            <div class="task-center-actions">
              <button class="secondary-btn" type="button" @click="openTaskFromCenter(task)">打开任务</button>
              <button v-if="canDownloadTask(task)" class="primary-btn" type="button" @click="downloadTask(task)">下载结果</button>
            </div>
          </div>
        </article>

        <div v-if="!taskCenterTasks.length" class="task-center-empty">
          <b>当前筛选暂无任务</b>
          <span>新建任务或生成方案后，这里会显示 Agent 执行记录。</span>
        </div>
      </div>
    </div>
  </section>
</template>
