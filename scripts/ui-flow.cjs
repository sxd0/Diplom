if (process.env.WEB_URL && !process.env.FRONTEND_URL) process.env.FRONTEND_URL = process.env.WEB_URL;
require('../Frontend/tests/integration.cjs');
