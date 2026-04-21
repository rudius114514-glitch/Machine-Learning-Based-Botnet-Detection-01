import { reactive } from "vue";

export type TaskType = "single" | "compare";

export type SummaryCard = {
  total: number;
  attack_count: number;
  normal_count: number;
  attack_rate: number;
  high_risk_count: number;
  selected_model: string;
  feature_scheme: string;
};

export type ChartItem = {
  name: string;
  value: number;
};

export type RecordRow = Record<string, string | number | boolean>;

export type CompareResultItem = {
  task_id: string;
  model_key: string;
  model_name: string;
  threshold: number;
  high_risk_threshold: number;
  feature_scheme: string;
  features_used: string[];
  extraction_report: Record<string, unknown>;
  summary: SummaryCard;
  behavior_summary: ChartItem[];
  family_summary: ChartItem[];
  risk_summary: ChartItem[];
  source_ip_topn: Array<{ source_ip: string; attack_count: number }>;
  records: RecordRow[];
};

export type DetectionResult = {
  task_id: string;
  created_at?: string | null;
  task_type: TaskType;
  input_mode: string;
  input_source_key?: string | null;
  filename: string;
  model_key?: string | null;
  model_name?: string | null;
  threshold: number;
  high_risk_threshold: number;
  feature_scheme: string;
  features_used: string[];
  extraction_report: Record<string, unknown>;
  summary: SummaryCard;
  behavior_summary: ChartItem[];
  family_summary: ChartItem[];
  risk_summary: ChartItem[];
  source_ip_topn: Array<{ source_ip: string; attack_count: number }>;
  records: RecordRow[];
  preview?: RecordRow[];
  compare_summary?: {
    compared_models: number;
    model_keys: string[];
    model_names: string[];
    min_attack_rate: number;
    max_attack_rate: number;
    attack_rate_gap: number;
  } | null;
  compare_results: CompareResultItem[];
};

export type HistoryItem = {
  task_id: string;
  created_at?: string | null;
  task_type: TaskType;
  filename: string;
  model_name: string;
  feature_scheme: string;
  attack_count: number;
  total: number;
  attack_rate: number;
  model_count: number;
};

export type SampleOption = {
  key: string;
  name: string;
  filename: string;
  description: string;
};

export type ModelOption = {
  label: string;
  value: string;
  available: boolean;
  featureScheme: string;
  metrics?: Record<string, string>;
};

export const detectionStore = reactive({
  lastResult: null as DetectionResult | null,
  history: [] as HistoryItem[],
});
