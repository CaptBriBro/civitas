import { writable } from 'svelte/store';

export const API_BASE = typeof window !== 'undefined'
	? '/api/v1'
	: 'http://localhost:8069/api/v1';

export interface AppSettings {
	civitas_mode: string;
	civitas_dev_url: string;
	civitas_remote_url: string;
	ollama_url: string;
	user_token: string | null;
}

export interface ServerStatus {
	connected: boolean;
	server_url: string;
	status: string;
	mode: string;
	has_token: boolean;
	user?: {
		id?: string;
		email?: string;
		username?: string;
		full_name?: string;
		display_name?: string;
	} | null;
}


export const settingsStore = writable<AppSettings>({
	civitas_mode: 'dev',
	civitas_dev_url: 'http://localhost:8030/api/v1',
	civitas_remote_url: 'https://api.civitas.org/api/v1',
	ollama_url: 'http://localhost:11434',
	user_token: null
});

export const serverStatusStore = writable<ServerStatus>({
	connected: false,
	server_url: 'http://localhost:8030/api/v1',
	status: 'testing',
	mode: 'dev',
	has_token: false
});

export async function fetchSettings() {
	try {
		const res = await fetch(`${API_BASE}/settings`);
		if (res.ok) {
			const data = await res.json();
			settingsStore.set(data);
		}
	} catch (e) {
		console.error('Failed to fetch settings:', e);
	}
}

export async function fetchServerStatus() {
	try {
		const res = await fetch(`${API_BASE}/server/status`);
		if (res.ok) {
			const data = await res.json();
			serverStatusStore.set(data);
		}
	} catch (e) {
		serverStatusStore.set({
			connected: false,
			server_url: 'http://localhost:8030/api/v1',
			status: 'offline',
			mode: 'dev',
			has_token: false
		});
	}
}
