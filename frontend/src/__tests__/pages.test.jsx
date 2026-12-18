/**
 * Test d'affichage des 8 pages avec les VRAIES réponses de l'API Flask
 * (fixtures.json est généré par backend/tests/make_frontend_fixtures.py).
 * Vérifie qu'aucune page ne plante, n'affiche d'erreur, et affiche les vrais chiffres des agents.
 */
import React from 'react'
import { MemoryRouter } from 'react-router-dom'
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import fixtures from './fixtures.json'

vi.mock('../services/api', () => {
  const fx = fixtures
  const fn = (name) => vi.fn(() => Promise.resolve(fx[name]))
  const names = Object.keys(fx)
  const mocks = Object.fromEntries(names.map((n) => [n, fn(n)]))
  return {
    ...mocks,
    runSingleAgent: vi.fn(() => Promise.resolve({ status: 'completed', duration_ms: 10 })),
    runWorkflow: vi.fn(() => Promise.resolve({ run_id: 'wf-test' })),
    fetchWorkflowStatus: vi.fn(() => Promise.resolve({ status: 'running', steps: {} })),
    extractErrorMessage: (e) => String(e?.message || e),
    api: {},
  }
})
vi.mock('../components/LeafletMap', () => ({ LeafletMap: () => <div data-testid="map" />, default: () => <div data-testid="map" /> }))

import { DashboardPage } from '../pages/DashboardPage'
import { MaritimeMonitoringPage } from '../pages/MaritimeMonitoringPage'
import { DemandForecastingPage } from '../pages/DemandForecastingPage'
import { SimulationPage } from '../pages/SimulationPage'
import { RiskManagementPage } from '../pages/RiskManagementPage'
import { RecommendationsPage } from '../pages/RecommendationsPage'
import { AgentsCenterPage } from '../pages/AgentsCenterPage'
import { DataSourcesPage } from '../pages/DataSourcesPage'

afterEach(cleanup)

async function show(Page) {
  const view = render(
    <MemoryRouter>
      <Page />
    </MemoryRouter>,
  )
  // la page est prête quand son contenu est affiché (les écrans de chargement sont très courts)
  await waitFor(() => expect(view.container.textContent.length).toBeGreaterThan(400), { timeout: 8000 })
  return view
}

const PAGES = [
  ['Dashboard', DashboardPage],
  ['Maritime', MaritimeMonitoringPage],
  ['Prévision de la demande', DemandForecastingPage],
  ['Simulation', SimulationPage],
  ['Risques', RiskManagementPage],
  ['Recommandations', RecommendationsPage],
  ['Agents & workflow', AgentsCenterPage],
  ['Sources de données', DataSourcesPage],
]

describe('pages avec les données réelles des agents', () => {
  for (const [name, Page] of PAGES) {
    it(`${name} s'affiche sans erreur`, async () => {
      const { container } = await show(Page)
      expect(screen.queryByText('Erreur ou ressource manquante')).toBeNull()
      expect(container.textContent.length).toBeGreaterThan(200)
      expect(container.textContent).not.toMatch(/undefined|NaN|\[object Object\]/)
    })
  }

  it('Dashboard : affiche les KPI exacts des agents', async () => {
    const { container } = await show(DashboardPage)
    const k = fixtures.fetchDashboardSummary.kpis
    const text = container.textContent.replace(/\s|\u202f|\u00a0/g, '')
    expect(text).toContain(String(k.active_risks.value))
    expect(text).toContain(String(k.active_recommendations.value))
  })

  it('Risques : les niveaux affichés suivent les seuils des agents', async () => {
    const { container } = await show(RiskManagementPage)
    expect(container.textContent).toMatch(/P ≥ 75 %/)
    expect(container.textContent).toMatch(/P < 25 %/)
  })

  it('Recommandations : le nombre de séries affiché est celui de l\'Agent 4 (pas une valeur figée)', async () => {
    const { container } = await show(RecommendationsPage)
    const n = fixtures.fetchRecommendations.summary.n_series_analysed
    expect(container.textContent).toContain(`sur les ${n} séries à risque`)
  })
})
