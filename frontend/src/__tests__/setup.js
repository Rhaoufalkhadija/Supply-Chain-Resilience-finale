// jsdom n'implémente pas ResizeObserver (utilisé par Recharts) : simple substitut pour les tests
globalThis.ResizeObserver = class {
  observe() {}
  unobserve() {}
  disconnect() {}
}
