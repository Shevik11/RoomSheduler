import axios from "axios";
import type { AxiosInstance, AxiosResponse, AxiosError } from "axios";
import { API_BASE_URL } from "../constants/schedule";

const httpClient: AxiosInstance = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
});

// Request interceptor - only log errors in production
httpClient.interceptors.request.use(
  (config) => {
    // Only log in development
    if (import.meta.env.DEV) {
      console.log(`API Request: ${config.method?.toUpperCase()} ${config.url}`, {
        params: config.params,
        data: config.data,
      });
    }
    return config;
  },
  (error) => {
    // Always log errors
    console.error("Request Error:", error);
    return Promise.reject(error instanceof Error ? error : new Error(String(error)));
  },
);

// Response interceptor - only log errors in production
httpClient.interceptors.response.use(
  (response: AxiosResponse) => {
    // Only log in development
    if (import.meta.env.DEV) {
      console.log(
        `API Response: ${response.config.method?.toUpperCase()} ${response.config.url}`,
        {
          status: response.status,
        },
      );
    }
    return response;
  },
  (error: AxiosError) => {
    // Always log errors
    console.error("API Error:", {
      url: error.config?.url,
      method: error.config?.method?.toUpperCase(),
      status: error.response?.status,
      statusText: error.response?.statusText,
      message: error.message,
    });
    return Promise.reject(error instanceof Error ? error : new Error(String(error)));
  },
);

export default httpClient;
