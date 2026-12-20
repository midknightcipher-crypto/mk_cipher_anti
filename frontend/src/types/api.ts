export interface ApiErrorDetail {
  field: string;
  message: string;
  type?: string;
}

export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
    details: ApiErrorDetail[];
  };
  request_id: string | null;
}

export interface HealthResponse {
  status: "ok" | "degraded";
  service: string;
  version: string;
  environment: string;
  default_currency: string;
  timestamp: string;
  database: {
    status: "up" | "down";
    latency_ms: number | null;
    alembic_revision?: string | null;
    table_count?: number | null;
  };
}
