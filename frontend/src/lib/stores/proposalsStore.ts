import { writable } from 'svelte/store';
import { API_BASE } from './appState';

export interface LocalProposalItem {
	id: string;
	title: string;
	target_type: string;
	target_id?: string;
	reason: string;
	patch_json: string;
	status: string;
	server_proposal_id?: string;
	created_at: string;
	updated_at: string;
}

export const proposalsStore = writable<LocalProposalItem[]>([]);

export async function fetchProposals() {
	try {
		const res = await fetch(`${API_BASE}/proposals`);
		if (res.ok) {
			const data = await res.json();
			proposalsStore.set(data);
		}
	} catch (e) {
		console.error('Failed to fetch proposals:', e);
	}
}
