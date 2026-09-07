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
	task_id?: string;
	supporters?: number;
	fingerprint?: string;
	submitted_by?: string;
	approved_by?: string;
	created_at: string;
	updated_at: string;
}

export interface ProposalComparisonResult {
	proposal_a: {
		id: string;
		title?: string;
		fingerprint?: string;
		status: string;
		task_id?: string;
		target_id?: string;
		supporters?: number;
	};
	proposal_b: {
		id: string;
		title?: string;
		fingerprint?: string;
		status: string;
		task_id?: string;
		target_id?: string;
		supporters?: number;
	};
	relationship: string; // 'DUPLICATE' | 'ALTERNATIVE' | 'SUPERSEDED'
	consensus_score: number; // 0.0 to 1.0
	is_identical: boolean;
	common_operations_count: number;
	differences_count: number;
	common_relations: any[];
	exclusive_to_a: any[];
	exclusive_to_b: any[];
}

export const proposalsStore = writable<LocalProposalItem[]>([]);
export const remoteProposalsStore = writable<any[]>([]);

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

export async function fetchRemoteProposals(): Promise<any[]> {
	try {
		const res = await fetch(`${API_BASE}/proposals/remote`);
		if (res.ok) {
			const data = await res.json();
			const items = data.items || [];
			remoteProposalsStore.set(items);
			return items;
		}
	} catch (e) {
		console.error('Failed to fetch remote proposals:', e);
	}
	return [];
}

export async function compareProposals(idA: string, idB: string): Promise<ProposalComparisonResult | null> {
	try {
		const res = await fetch(`${API_BASE}/proposals/${idA}/compare/${idB}`);
		if (res.ok) {
			return await res.json();
		}
	} catch (e) {
		console.error('Failed to compare proposals:', e);
	}
	return null;
}
