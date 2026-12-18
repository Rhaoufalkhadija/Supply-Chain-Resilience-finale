import React from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { MainLayout } from './layouts/MainLayout'
import { AgentsCenterPage } from './pages/AgentsCenterPage'
import { DashboardPage } from './pages/DashboardPage'
import { DataSourcesPage } from './pages/DataSourcesPage'
import { DemandForecastingPage } from './pages/DemandForecastingPage'
import { MaritimeMonitoringPage } from './pages/MaritimeMonitoringPage'
import { RecommendationsPage } from './pages/RecommendationsPage'
import { RiskManagementPage } from './pages/RiskManagementPage'
import { SimulationPage } from './pages/SimulationPage'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<MainLayout />}>
          <Route index element={<DashboardPage />} />
          <Route path="maritime" element={<MaritimeMonitoringPage />} />
          <Route path="forecasting" element={<DemandForecastingPage />} />
          <Route path="simulation" element={<SimulationPage />} />
          <Route path="risks" element={<RiskManagementPage />} />
          <Route path="recommendations" element={<RecommendationsPage />} />
          <Route path="agents" element={<AgentsCenterPage />} />
          <Route path="data-sources" element={<DataSourcesPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
