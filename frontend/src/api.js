import axios from 'axios';
const API_HOST = import.meta.env.VITE_API_URL || `${window.location.protocol}//${window.location.hostname}:8000/api`;
const api = axios.create({baseURL: API_HOST, timeout: 15000});
api.interceptors.request.use(config=>{const token=localStorage.getItem('spp_token'); if(token) config.headers.Authorization=`Bearer ${token}`; return config;});
export default api;
