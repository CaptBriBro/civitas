import { writable } from 'svelte/store';
import { API_BASE } from './appState';

export interface OllamaStatus {
	active: boolean;
	url: string;
	model_count: number;
	models: string[];
	error?: string;
}

export interface HwBenchmark {
	ram_total_gb: number;
	ram_available_gb: number;
	ram_used_percent: number;
	cpu_cores: number;
	cpu_freq_ghz: number;
	os: string;
	recommendation: string;
	recommended_sizes: string[];
}

export interface CatalogModel {
	name: string;
	size: string;
	params: string;
	description: string;
	category: string;
	installed: boolean;
}

export const ollamaStatusStore = writable<OllamaStatus>({
	active: false,
	url: 'http://localhost:11434',
	model_count: 0,
	models: []
});

export const hwBenchmarkStore = writable<HwBenchmark | null>(null);
export const modelCatalogStore = writable<CatalogModel[]>([]);

export async function fetchOllamaStatus() {
	try {
		const res = await fetch(`${API_BASE}/ollama/status`);
		if (res.ok) {
			const data = await res.json();
			ollamaStatusStore.set(data);
		}
	} catch (e) {
		ollamaStatusStore.set({
			active: false,
			url: 'http://localhost:11434',
			model_count: 0,
			models: [],
			error: String(e)
		});
	}
}

export async function fetchHwBenchmark() {
	try {
		const res = await fetch(`${API_BASE}/ollama/benchmark`);
		if (res.ok) {
			const data = await res.json();
			hwBenchmarkStore.set(data);
		}
	} catch (e) {
		console.error('Failed to fetch hardware benchmark:', e);
	}
}

export async function fetchModelCatalog() {
	try {
		const res = await fetch(`${API_BASE}/ollama/catalog`);
		if (res.ok) {
			const data: CatalogModel[] = await res.json();
			modelCatalogStore.set(data);
		}
	} catch (e) {
		console.error('Failed to fetch model catalog:', e);
	}
}
