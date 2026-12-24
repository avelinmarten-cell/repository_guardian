export const API_STATUS = Object.freeze({
  disabled: "disabled",
});

export function createApiAdapter(options = {}) {
  const status = options.status ?? API_STATUS.disabled;
  return {
    status,
    async request() {
      throw new Error(
        "API integration is intentionally disabled. Repository Guardian works only with local storage.",
      );
    },
  };
}

export const apiAdapter = createApiAdapter();
