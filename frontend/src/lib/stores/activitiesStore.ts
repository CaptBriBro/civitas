import { writable } from 'svelte/store';
import { API_BASE, fetchServerStatus } from './appState';


export interface LegalArticle {
	article: string;
	rubrica: string;
	text: string;
}

export interface TaskResult {
	task_id: string;
	title: string;
	task_type: string;
	articles_count: number;
	completed_at: string;
	articles: LegalArticle[];
	summary: string;
}

export interface LocalTaskItem {
	id: string;
	title: string;
	description: string;
	task_type: string;
	status: string;
	progress: number;
	logs?: string;
	result?: TaskResult | any;
	created_at: string;
	updated_at?: string;
}

export const tasksStore = writable<LocalTaskItem[]>([]);

export async function fetchTasks() {
	try {
		const res = await fetch(`${API_BASE}/tasks`);
		if (res.ok) {
			const data = await res.json();
			tasksStore.set(data);
		}
	} catch (e) {
		console.error('Failed to fetch tasks:', e);
	}
}

export async function fetchTaskDetail(taskId: string): Promise<LocalTaskItem | null> {
	try {
		const res = await fetch(`${API_BASE}/tasks/${taskId}`);
		if (res.ok) {
			return await res.json();
		}
	} catch (e) {
		console.error(`Failed to fetch task detail for ${taskId}:`, e);
	}
	return null;
}

export async function runTask(taskId: string, resume: boolean = true) {
	try {
		const res = await fetch(`${API_BASE}/tasks/${taskId}/run?resume=${resume}`, { method: 'POST' });
		if (res.ok) {
			await fetchTasks();
		}
	} catch (e) {
		console.error('Failed to run task:', e);
	}
}

export async function resetTask(taskId: string) {
	try {
		const res = await fetch(`${API_BASE}/tasks/${taskId}/reset`, { method: 'POST' });
		if (res.ok) {
			await fetchTasks();
		}
	} catch (e) {
		console.error('Failed to reset task:', e);
	}
}

export async function resetAllTasks(): Promise<boolean> {
	try {
		const res = await fetch(`${API_BASE}/reset-all`, { method: 'POST' });
		if (res.ok) {
			await fetchTasks();
			return true;
		}
	} catch (e) {
		console.error('Failed to reset all tasks:', e);
	}
	return false;
}

export async function submitTaskToServer(taskId: string, token?: string): Promise<{ success: boolean; message: string }> {
	try {
		const url = token ? `${API_BASE}/tasks/${taskId}/submit?token=${encodeURIComponent(token)}` : `${API_BASE}/tasks/${taskId}/submit`;
		const res = await fetch(url, { method: 'POST' });
		let data: any = {};
		try {
			data = await res.json();
		} catch {
			data = { detail: await res.text() };
		}
		if (res.ok && data.success) {
			await fetchTasks();
			await fetchServerStatus();
			return { success: true, message: data.message || 'Proposta sottomessa con successo sul server Civitas.' };
		} else {
			return { success: false, message: data.detail || data.message || `Errore HTTP ${res.status} durante la sottomissione.` };
		}
	} catch (e) {
		return { success: false, message: `Errore di connessione: ${String(e)}` };
	}
}


