import axios, { type AxiosError } from 'axios';

export type ApiError = Error & { code: string };

type ErrorBody = { detail?: unknown; code?: string };

const client = axios.create({
  baseURL: import.meta.env.VITE_API_URL || 'http://localhost:8000/api',
});

client.interceptors.response.use(
  (response) => response,
  (error: AxiosError<ErrorBody>) => {
    const body = error.response?.data;
    const detail = body?.detail;
    let message: string | undefined;

    if (typeof detail === 'string' && detail.trim()) {
      message = detail;
    } else if (detail !== undefined && detail !== null) {
      try {
        message = JSON.stringify(detail);
      } catch {
        // A malformed response must not hide the original request failure.
      }
    }

    const apiError: ApiError = Object.assign(
      new Error(message || error.message || 'Unable to reach the server. Please try again.'),
      { code: body?.code ?? error.code ?? 'REQUEST_FAILED' },
    );
    return Promise.reject(apiError);
  },
);

export default client;
