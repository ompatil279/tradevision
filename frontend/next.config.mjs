const config = {
  devIndicators: false,
  async rewrites() {
    return [
      {
        source: "/api/health",
        destination:
          (process.env.API_ORIGIN || "http://127.0.0.1:8000") + "/health",
      },
    ];
  },
};
export default config;
