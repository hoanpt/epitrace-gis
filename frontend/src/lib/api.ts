const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

export function getStoredToken(): string | null {
  return localStorage.getItem("epitrace_token");
}

export function setStoredToken(token: string | null) {
  if (token) {
    localStorage.setItem("epitrace_token", token);
  } else {
    localStorage.removeItem("epitrace_token");
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let message = `Lỗi máy chủ (${res.status})`;
    try {
      const errBody = await res.json();
      if (errBody?.detail) {
        message = typeof errBody.detail === "string" ? errBody.detail : JSON.stringify(errBody.detail);
      }
    } catch {
      // ignore json parse failure
    }
    throw new Error(message);
  }

  const contentType = res.headers.get("content-type") || "";
  if (contentType.includes("text/csv")) {
    return (await res.text()) as unknown as T;
  }
  return res.json();
}

export const api = {
  login: (username: string, password: string) =>
    request<{ access_token: string; user: any }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),
  getMe: () => request<any>("/auth/me"),
  getOrganizations: () => request<any[]>("/organizations"),
  getAdministrativeAreas: () => request<any[]>("/administrative-areas"),
  getDiseases: () => request<any[]>("/diseases"),
  getRules: () => request<any[]>("/rules"),
  createDraftRule: (payload: any) =>
    request<any>("/rules", { method: "POST", body: JSON.stringify(payload) }),
  approveRule: (ruleId: string, payload: any) =>
    request<any>(`/rules/${ruleId}/approve`, { method: "POST", body: JSON.stringify(payload) }),
  getOutbreaks: () => request<any[]>("/outbreaks"),
  getPersons: (q?: string) => request<any[]>(`/persons${q ? `?q=${encodeURIComponent(q)}` : ""}`),
  getDuplicateCandidates: () => request<any[]>("/persons/duplicates"),
  createPerson: (payload: any) => request<any>("/persons", { method: "POST", body: JSON.stringify(payload) }),
  getCases: (params?: Record<string, string>) => {
    const qs = params ? new URLSearchParams(Object.entries(params).filter(([, v]) => v)).toString() : "";
    return request<any[]>(`/cases${qs ? `?${qs}` : ""}`);
  },
  getCaseDetail: (caseId: string) => request<any>(`/cases/${caseId}`),
  createCase: (payload: any) => request<any>("/cases", { method: "POST", body: JSON.stringify(payload) }),
  updateCaseClassification: (caseId: string, payload: { classification: string; reason: string }) =>
    request<any>(`/cases/${caseId}/classification`, { method: "PATCH", body: JSON.stringify(payload) }),
  addInvestigation: (caseId: string, payload: any) =>
    request<any>(`/cases/${caseId}/investigations`, { method: "POST", body: JSON.stringify(payload) }),
  addLabResult: (caseId: string, payload: any) =>
    request<any>(`/cases/${caseId}/lab-results`, { method: "POST", body: JSON.stringify(payload) }),
  getLocations: () => request<any[]>("/locations"),
  createLocation: (payload: any) => request<any>("/locations", { method: "POST", body: JSON.stringify(payload) }),
  getLocationVisits: (personId?: string) =>
    request<any[]>(`/location-visits${personId ? `?person_id=${personId}` : ""}`),
  createLocationVisit: (payload: any) =>
    request<any>("/location-visits", { method: "POST", body: JSON.stringify(payload) }),
  getEvents: (outbreakId?: string) =>
    request<any[]>(`/events${outbreakId ? `?outbreak_id=${outbreakId}` : ""}`),
  getExposures: (params?: Record<string, string>) => {
    const qs = params ? new URLSearchParams(Object.entries(params).filter(([, v]) => v)).toString() : "";
    return request<any[]>(`/exposures${qs ? `?${qs}` : ""}`);
  },
  createExposure: (payload: any) => request<any>("/exposures", { method: "POST", body: JSON.stringify(payload) }),
  reviewExposure: (exposureId: string, payload: { decision: string; reason?: string; exposure_type?: string }) =>
    request<any>(`/exposures/${exposureId}/review`, { method: "POST", body: JSON.stringify(payload) }),
  getFollowups: (outbreakId?: string) =>
    request<any[]>(`/followups${outbreakId ? `?outbreak_id=${outbreakId}` : ""}`),
  addDailyMonitoring: (followupId: string, payload: any) =>
    request<any>(`/followups/${followupId}/daily-monitoring`, { method: "POST", body: JSON.stringify(payload) }),
  convertToCase: (followupId: string, payload: any) =>
    request<any>(`/followups/${followupId}/convert-to-case`, { method: "POST", body: JSON.stringify(payload) }),
  getGisWorkspace: (params?: Record<string, string>) => {
    const qs = params ? new URLSearchParams(Object.entries(params).filter(([, v]) => v)).toString() : "";
    return request<any>(`/gis/workspace${qs ? `?${qs}` : ""}`);
  },
  getGraph: (params: Record<string, string>) => {
    const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v)).toString();
    return request<any>(`/graph?${qs}`);
  },
  analyzeSpatialTemporal: (payload: { outbreak_id: string; distance_threshold_m: number; persist_candidates: boolean }) =>
    request<any>("/spatial-temporal/analyze", { method: "POST", body: JSON.stringify(payload) }),
  getClusters: (outbreakId: string) => request<any>(`/clusters?outbreak_id=${outbreakId}`),
  getDashboardSummary: (outbreakId?: string) =>
    request<any>(`/dashboard/summary${outbreakId ? `?outbreak_id=${outbreakId}` : ""}`),
  getTasks: (outbreakId?: string) => request<any[]>(`/tasks${outbreakId ? `?outbreak_id=${outbreakId}` : ""}`),
  updateTask: (taskId: string, status: string) =>
    request<any>(`/tasks/${taskId}`, { method: "PATCH", body: JSON.stringify({ status }) }),
  getAlerts: (outbreakId?: string) => request<any[]>(`/alerts${outbreakId ? `?outbreak_id=${outbreakId}` : ""}`),
  acknowledgeAlert: (alertId: string) => request<any>(`/alerts/${alertId}/acknowledge`, { method: "POST" }),
  getAuditLogs: (limit = 100) => request<any[]>(`/audit-logs?limit=${limit}`),
  exportReport: (scope: "summary" | "linelist", outbreakId?: string) => {
    const qs = new URLSearchParams({ scope, ...(outbreakId ? { outbreak_id: outbreakId } : {}) }).toString();
    return request<string>(`/reports/export?${qs}`);
  },
};
