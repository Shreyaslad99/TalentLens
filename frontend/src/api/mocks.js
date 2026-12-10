// Centralized mock responses (clearly labeled MOCK) for any unbuilt or mock-toggled endpoints.
// All real endpoints are wired in client.js; toggle USE_MOCKS only when explicitly testing unbuilt APIs.

export const USE_MOCKS = false

export const MOCK_DATA = {
  mockFlag: true,
  label: 'MOCK DATA — Not from backend',
  health: { status: 'ok', mock: true },
}

export function withMockLabel(payload) {
  return {
    ...payload,
    _mock: true,
    _mockLabel: MOCK_DATA.label,
  }
}
