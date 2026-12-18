import axios from 'axios'

const baseURL = import.meta.env.VITE_API_BASE_URL || '/api'

export const api = axios.create({
  baseURL,
  timeout: 120000,
  headers: {
    'Content-Type': 'application/json',
  },
})

export function extractErrorMessage(err) {
  if (err?.response?.data?.error) {
    return err.response.data.error
  }
  if (err?.message) {
    return err.message
  }
  return 'Erreur de communication avec le serveur Flask.'
}

// Dashboard
export const fetchHealth = () => api.get('/health').then((r) => r.data)
export const fetchDashboardSummary = () => api.get('/dashboard/summary').then((r) => r.data)

// Maritime (Agent 1)
export const fetchMaritimeSummary = () => api.get('/maritime/summary').then((r) => r.data)
export const fetchMaritimeSignals = (params) => api.get('/maritime/signals', { params }).then((r) => r.data)
export const fetchMaritimeAnomalies = (params) => api.get('/maritime/anomalies', { params }).then((r) => r.data)
export const fetchMaritimeCongestion = (params) => api.get('/maritime/congestion', { params }).then((r) => r.data)
export const fetchMaritimeMap = (params) => api.get('/maritime/map', { params }).then((r) => r.data)

// Demand Forecasting (Agent 2)
export const fetchForecastOverview = () => api.get('/forecast/overview').then((r) => r.data)
export const fetchForecastProducts = (params) => api.get('/forecast/products', { params }).then((r) => r.data)
export const fetchProductForecast = (seriesId, horizon = 28) =>
  api.get(`/forecast/${encodeURIComponent(seriesId)}`, { params: { horizon } }).then((r) => r.data)

// Inventory & Simulation (Agent 3)
export const fetchInventorySummary = () => api.get('/inventory/summary').then((r) => r.data)
export const runSimulation = (payload) => api.post('/simulation/run', payload).then((r) => r.data)
export const fetchSimulationHistory = (limit = 15) =>
  api.get('/simulation/history', { params: { limit } }).then((r) => r.data)
export const fetchSimulationById = (simId) => api.get(`/simulation/${simId}`).then((r) => r.data)

// Risks
export const fetchRisks = (params) => api.get('/risks', { params }).then((r) => r.data)

// Recommendations (Agent 4)
export const fetchRecommendations = (params) => api.get('/recommendations', { params }).then((r) => r.data)
export const simulateStrategy = (payload) => api.post('/recommendations/simulate', payload).then((r) => r.data)
export const validateStrategy = (seriesId, payload) =>
  api.post(`/recommendations/${encodeURIComponent(seriesId)}/validate`, payload).then((r) => r.data)

// Agents & LangGraph Workflow
export const fetchAgentsStatus = () => api.get('/agents/status').then((r) => r.data)
export const fetchAgentsLogs = (params) => api.get('/agents/logs', { params }).then((r) => r.data)
export const runSingleAgent = (agentId) => api.post(`/agents/${agentId}/run`).then((r) => r.data)
export const runWorkflow = (payload) => api.post('/workflow/run', payload).then((r) => r.data)
export const fetchWorkflowStatus = (runId) => api.get(`/workflow/${runId}/status`).then((r) => r.data)
export const fetchWorkflowHistory = (limit = 15) =>
  api.get('/workflow/history', { params: { limit } }).then((r) => r.data)
export const fetchWorkflowGraph = () => api.get('/workflow/graph').then((r) => r.data)

// Data Sources
export const fetchDataSources = () => api.get('/data-sources').then((r) => r.data)
