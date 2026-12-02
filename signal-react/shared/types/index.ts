export interface Entry {
  id: string;
  doc_id: string;
  created_at: string;
  raw_url: string | null;
  source_type: string;
  instagram_meta: InstagramMeta | null;
  repos: RepoData[] | null;
  title: string;
  summary: string;
  verdict: string;
  category: Category;
  tags: string[] | null;
  implementability: string;
  work_relevance: string;
  opencode_fit: string;
  confidence: number;
  model_used: string;
  enrichment: EnrichmentData | null;
  laya_decision?: string;
  laya_confidence?: number;
  next_steps?: string[];
}

export interface InstagramMeta {
  author: string | null;
  likes: number;
  caption: string | null;
  is_video: boolean;
  is_carousel: boolean;
  cards?: InstagramCard[];
  transcript?: string;
}

export interface InstagramCard {
  image_url: string;
  text?: string;
}

export interface RepoData {
  full_name: string;
  url: string;
  stars?: number;
  description?: string;
  language?: string;
  topics?: string[];
  updated_at?: string;
}

export interface EnrichmentData {
  entities: Entity[];
  entity_summary: string;
  github_results: GitHubRepo[];
  link_results: LinkResult[];
  key_findings: string[];
  resources: Resource[];
  verdict_update: 'confirmed' | 'strengthened' | 'weakened' | 'unchanged';
  rigor_notes: string;
  enriched_at: string;
  enrichment_time: number;
}

export interface Entity {
  name: string;
  type: 'tool' | 'framework' | 'paper' | 'repo' | 'person' | 'concept';
  reason: string;
}

export interface GitHubRepo {
  name: string;
  url: string;
  stars: number;
  description: string;
  language: string;
  topics: string[];
  updated_at: string;
  source: string;
  readme_snippet?: string;
  error?: string;
}

export interface LinkResult {
  url: string;
  title: string;
  snippet: string;
  source: string;
}

export interface Resource {
  name: string;
  url: string;
  description: string;
  relevance: string;
}

export type Category = 
  | 'viable'
  | 'work'
  | 'vaporware'
  | 'redundant'
  | 'watch'
  | 'mixed';

export interface Job {
  id: string;
  raw_input: string;
  source_type: string;
  provider: string | null;
  tier_override: string | null;
  base_url: string | null;
  model_override: string | null;
  run_enrich: number;
  status: JobStatus;
  error: string | null;
  created_at: string;
  updated_at: string;
  entry_id: string | null;
  attempts?: number;
}

export type JobStatus = 'queued' | 'running' | 'done' | 'failed';

export interface Stats {
  total: number;
  categories: Record<Category, number>;
  sources: Record<string, number>;
  top_tags: [string, number][];
}

export interface EntryListResponse {
  entries: Entry[];
  total: number;
}

export interface JobListResponse {
  jobs: Job[];
  total: number;
}

export interface Provider {
  label: string;
  base_url: string;
  api_key: string | null;
  model: string;
}

export interface AnalyzeRequest {
  raw_input: string;
  source_type?: string;
  provider?: string;
  tier_override?: string;
  base_url?: string;
  model_override?: string;
  run_enrich?: boolean;
  api_key?: string;
}

export interface AnalyzeResponse {
  entry: Entry;
  notices: string[];
}

export interface JobCreateRequest {
  raw_input: string;
  source_type: string;
  provider: string;
  tier_override: string | null;
  base_url: string | null;
  model_override: string | null;
  run_enrich: number;
}

export interface EntryCreateRequest {
  raw_input: string;
  source_type?: string;
  provider?: string;
  tier_override?: string;
  base_url?: string;
  model_override?: string;
  run_enrich?: boolean;
  api_key?: string;
}