import axios, { AxiosInstance, AxiosError } from 'axios';
import type {
  Entry,
  EntryListResponse,
  Job,
  JobListResponse,
  Stats,
  Provider,
  AnalyzeRequest,
  AnalyzeResponse,
  JobCreateRequest,
} from '@shared/index';

const API_BASE = '/api';

interface ErrorResponse {
  detail?: string;
  message?: string;
}

interface AuthStatus {
  authenticated: boolean;
  password_set: boolean;
}

interface AuthResponse {
  ok: boolean;
}

class ApiClient {
  private client: AxiosInstance;

  constructor() {
    this.client = axios.create({
      baseURL: API_BASE,
      headers: {
        'Content-Type': 'application/json',
      },
      timeout: 300000, // 5 min for analysis
      withCredentials: true, // Send cookies
    });

    this.client.interceptors.response.use(
      (response) => response,
      (error: AxiosError<ErrorResponse>) => {
        const message = error.response?.data?.detail || error.response?.data?.message || error.message || 'Request failed';
        return Promise.reject(new Error(message));
      }
    );
  }

  // Auth
  async getAuthStatus(): Promise<AuthStatus> {
    const response = await this.client.get<AuthStatus>('/auth/status');
    return response.data;
  }

  async login(password: string): Promise<AuthResponse> {
    const response = await this.client.post<AuthResponse>('/auth/login', new URLSearchParams({ password }), {
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    });
    return response.data;
  }

  async setupPassword(password: string): Promise<AuthResponse> {
    const response = await this.client.post<AuthResponse>('/auth/setup', new URLSearchParams({ password }), {
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    });
    return response.data;
  }

  async logout(): Promise<AuthResponse> {
    const response = await this.client.post<AuthResponse>('/auth/logout');
    return response.data;
  }

  // Entries
  async getEntries(params?: {
    search?: string;
    category?: string;
    limit?: number;
    offset?: number;
  }): Promise<EntryListResponse> {
    const response = await this.client.get<EntryListResponse>('/entries', { params });
    return response.data;
  }

  async getEntry(docId: string): Promise<Entry> {
    const response = await this.client.get<Entry>(`/entries/${docId}`);
    return response.data;
  }

  async createEntry(entryData: Partial<Entry>): Promise<Entry> {
    const response = await this.client.post<Entry>('/entries', entryData);
    return response.data;
  }

  async updateEntry(docId: string, fields: Partial<Entry>): Promise<Entry> {
    const response = await this.client.patch<Entry>(`/entries/${docId}`, fields);
    return response.data;
  }

  async deleteEntry(docId: string): Promise<void> {
    await this.client.delete(`/entries/${docId}`);
  }

  async getCategories(): Promise<{ colors: Record<string, string>; labels: Record<string, string> }> {
    const response = await this.client.get('/categories');
    return response.data;
  }

  // Jobs
  async getJobs(params?: { status?: string; limit?: number }): Promise<JobListResponse> {
    const response = await this.client.get<JobListResponse>('/jobs', { params });
    return response.data;
  }

  async createJob(jobData: JobCreateRequest): Promise<Job> {
    const response = await this.client.post<Job>('/jobs', jobData);
    return response.data;
  }

  async retryJob(jobId: string): Promise<Job> {
    const response = await this.client.post<Job>(`/jobs/${jobId}/retry`);
    return response.data;
  }

  // Stats
  async getStats(): Promise<Stats> {
    const response = await this.client.get<Stats>('/stats');
    return response.data;
  }

  // Analyze
  async analyze(request: AnalyzeRequest): Promise<AnalyzeResponse> {
    const response = await this.client.post<AnalyzeResponse>('/analyze', request);
    return response.data;
  }

  // Providers
  async getProviders(): Promise<Provider[]> {
    const response = await this.client.get<Provider[]>('/providers');
    return response.data;
  }
}

export const api = new ApiClient();