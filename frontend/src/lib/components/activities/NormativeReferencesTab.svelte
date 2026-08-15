<script lang="ts">
	import Badge from '$lib/components/ui/Badge.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import { AlertTriangle, Link2, Eye, RefreshCw, Play, ShieldAlert, FileText, ChevronRight, Scale, LayoutGrid, List, Sparkles, CheckCircle2, BookOpen, Landmark, Target, Trash2, Plus, MessageSquare, History, Pencil, X, Clock, Calendar } from 'lucide-svelte';
	import { settingsStore, API_BASE } from '$lib/stores/appState';
	import { ollamaStatusStore } from '$lib/stores/ollamaStore';

	interface Props {
		taskId: string;
		taskResult?: any;
		articles?: any[];
		normativeReferences?: any[];
		normativeRelations?: any[];
		ollamaActive: boolean;
		onrefresh: () => void;
		ondoublecheckllm?: (taskId: string, lawId: string, targetArticle: string, e?: Event) => void;
		showLiveChatDrawer?: boolean;
		liveChatArticle?: string;
		liveChatArticleText?: string;
	}

	let {
		taskId,
		taskResult,
		articles = [],
		normativeReferences = [],
		normativeRelations = [],
		ollamaActive,
		onrefresh,
		ondoublecheckllm,
		showLiveChatDrawer = $bindable(false),
		liveChatArticle = $bindable(''),
		liveChatArticleText = $bindable('')
	}: Props = $props();

	let candidateArticlesCount = $derived(
		(articles || []).filter((a: any) => a.candidate_score && a.candidate_score >= 0.5).length || articles.length
	);

	let loading = $state(false);
	let bulkJobInfo = $derived(taskResult?.active_llm_jobs?.bulk);
	let isBulkJobRunning = $derived(bulkJobInfo?.status === 'IN_PROGRESS' || loading);
	let isBulkJobStopped = $derived(bulkJobInfo?.status === 'STOPPED');

	import { onMount } from 'svelte';

	let now = $state(Date.now());
	onMount(() => {
		const timer = setInterval(() => {
			now = Date.now();
		}, 1000);
		return () => clearInterval(timer);
	});

	// Auto-polling effect to fetch live task progress every 2 seconds while AI job is running
	$effect(() => {
		const isRunning = bulkJobInfo?.status === 'IN_PROGRESS' || loading;
		if (isRunning && onrefresh) {
			const pollInterval = setInterval(() => {
				onrefresh();
			}, 2000);
			return () => clearInterval(pollInterval);
		}
	});

	let lastUpdatedTimeMs = $derived((() => {
		if (bulkJobInfo?.last_updated_at) {
			return typeof bulkJobInfo.last_updated_at === 'number'
				? bulkJobInfo.last_updated_at * 1000
				: new Date(bulkJobInfo.last_updated_at).getTime();
		}
		if (taskResult?.updated_at) {
			return new Date(taskResult.updated_at).getTime();
		}
		return now;
	})());

	let isBulkJobStale = $derived(
		bulkJobInfo?.status === 'STALE' ||
		(isBulkJobRunning && (now - lastUpdatedTimeMs > 180000))
	);

	async function stopLlmJobs() {
		try {
			await fetch(`${API_BASE}/stop-llm-jobs`, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({ task_id: taskId })
			});
			if (onrefresh) onrefresh();
		} catch (e) {
			console.error(e);
		}
	}

	let selectedModel = $state(
		$settingsStore?.default_ollama_model ||
		$ollamaStatusStore?.models?.find((m: string) => m.includes($settingsStore?.default_ollama_model || 'llama3.1')) ||
		$ollamaStatusStore?.models?.[0] ||
		'llama3.1:latest'
	);

	$effect(() => {
		const pref = $settingsStore?.default_ollama_model;
		const avail = $ollamaStatusStore?.models || [];
		if (pref && avail.includes(pref) && selectedModel !== pref) {
			selectedModel = pref;
		} else if (!selectedModel && avail.length > 0) {
			selectedModel = (pref && avail.find((m: string) => m.includes(pref))) || avail[0];
		}
	});
	let error = $state('');
	let successMsg = $state('');

	// Per-article view mode state: 'detailed' (default) or 'history'
	let articleViewModes = $state<Record<string, 'detailed' | 'history'>>({});
	let expandedArticleTexts = $state<Record<string, boolean>>({});
	let selectedArticleVersions = $state<Record<string, string>>({});

	function cleanArtId(val: any): string {
		if (!val) return '';
		const str = String(val).toLowerCase().trim();
		const match = str.match(/(\d+[\w\-]*)/);
		return match ? match[1].replace(/[^a-z0-9]/g, '') : str.replace(/[^a-z0-9]/g, '');
	}

	function getArticleVersions(articleName: string): any[] {
		if (!articleName) return [];
		const targetId = cleanArtId(articleName);
		return (taskResult?.article_versions || []).filter((v: any) => {
			const v1 = cleanArtId(v.article_id);
			const v2 = cleanArtId(v.source_article);
			const v3 = cleanArtId(v.article);
			return v1 === targetId || v2 === targetId || v3 === targetId;
		});
	}

	function getArticleObject(articleName: string): any {
		if (!articleName || !articles) return null;
		const targetId = cleanArtId(articleName);
		return (articles || []).find((a: any) => {
			const a1 = cleanArtId(a.article);
			const a2 = cleanArtId(a.id);
			const a3 = cleanArtId(a.numero);
			return a1 === targetId || a2 === targetId || a3 === targetId;
		});
	}

	function getArticleText(articleName: string, selectedVersionId?: string): string {
		if (!articleName) return '';
		const versions = getArticleVersions(articleName);
		if (versions.length > 0) {
			if (selectedVersionId) {
				const foundV = versions.find((v: any) => String(v.id || v.version_date || v.date) === String(selectedVersionId));
				if (foundV?.text) return foundV.text;
			}
			const latestV = versions[versions.length - 1];
			if (latestV?.text) return latestV.text;
		}
		const artObj = getArticleObject(articleName);
		return artObj?.text || artObj?.content || artObj?.body || '';
	}

	function getAnalyzedTextPortion(sourceArticle: string, selectedVersionId: string | undefined, fullText: string): string {
		if (!sourceArticle) return '';
		// Retrieve all relations for this article
		const rels = (normativeRelations || []).filter(r => cleanArtId(r.source_article) === cleanArtId(sourceArticle));
		
		// Filter relations for the selected version
		const matchingRels = rels.filter(r => {
			if (!selectedVersionId) return true;
			const vId = String(r.source_version_id || r.version_date || r.date || '');
			return cleanArtId(vId) === cleanArtId(selectedVersionId);
		});

		const evidences = matchingRels
			.map(r => r.source_evidence)
			.filter(Boolean)
			.map(e => e.trim());

		if (evidences.length > 0) {
			return Array.from(new Set(evidences)).map(e => `"... ${e} ..."`).join('\n\n');
		}

		return fullText ? (fullText.length > 200 ? fullText.slice(0, 200) + '...' : fullText) : '';
	}

	const models = $derived($ollamaStatusStore?.models || []);

	let analyzedArticlesLlm = $derived(
		new Set([
			...(taskResult?.llm_analyzed_articles || []),
			...(normativeRelations || [])
				.filter((r: any) => r.identification_method === 'OLLAMA_LLM_EXTRACTED' || r.identification_method === 'OLLAMA_LLM_AUTO' || (r.identification_label && r.identification_label.toLowerCase().includes('ollama')))
				.map((r: any) => r.source_article),
			...(articles || [])
				.filter((a: any) => a.identification_method === 'OLLAMA_LLM_VERIFIED' || a.status === 'REPEALED' || a.is_repealed || (a.llm_verification && Object.keys(a.llm_verification).length > 0))
				.map((a: any) => a.article)
		])
	);

	let existingSourceArticles = $derived(
		new Set([
			...(normativeRelations || []).map((r: any) => r.source_article),
			...(normativeReferences || []).map((r: any) => r.source_article)
		])
	);

	// Candidate relations identified by heuristic regex algorithm
	// Candidate relations identified by heuristic regex algorithm for articles and historical versions
	let candidateRelations = $derived.by(() => {
		const candidates: any[] = [];

		// 1. Heuristic from top-level articles
		for (const a of (articles || [])) {
			if (a.candidate_score && a.candidate_score >= 0.50 && !existingSourceArticles.has(a.article)) {
				const isLlmAnalyzed = analyzedArticlesLlm.has(a.article);
				const snippets = a.matched_snippets && a.matched_snippets.length > 0 ? a.matched_snippets : [
					a.matched_keywords && a.matched_keywords.length > 0 ? `Parole chiave: ${a.matched_keywords.join(', ')}` : 'Dicitura o nota di rinvio normativo nel testo'
				];
				for (let idx = 0; idx < snippets.length; idx++) {
					candidates.push({
						source_article: a.article,
						source_version_id: undefined,
						source_version_label: 'Testo Principale',
						family: 'REFERENCE',
						type: isLlmAnalyzed ? 'NO_RELATIONS_FOUND' : 'HEURISTIC_CANDIDATE',
						object_kind: isLlmAnalyzed ? 'EMPTY_AI_RESULT' : 'CANDIDATE',
						is_unconfirmed_by_llm: isLlmAnalyzed,
						source_evidence: snippets[idx],
						target: {
							raw_text: isLlmAnalyzed ? 'Rinvio regex non confermato da AI Engine' : `Rinvio normativo #${idx + 1} (in attesa di estrazione formale AI)`,
							provision: { article: null }
						},
						identification_method: isLlmAnalyzed ? 'OLLAMA_LLM_EMPTY' : 'REGEX_HEURISTIC',
						identification_label: isLlmAnalyzed ? 'Scansione Regex (Non confermato da AI)' : 'Scansione Testuale Automatica',
						confidence_score: Math.round((a.candidate_score || 0.75) * 100)
					});
				}
			}
		}

		// 2. Heuristic from versions
		for (const v of (taskResult?.article_versions || [])) {
			if (v.candidate_score && v.candidate_score >= 0.50) {
				const isLlmAnalyzed = analyzedArticlesLlm.has(v.source_article);
				const snippets = v.matched_snippets && v.matched_snippets.length > 0 ? v.matched_snippets : [
					v.matched_keywords && v.matched_keywords.length > 0 ? `Parole chiave: ${v.matched_keywords.join(', ')}` : 'Dicitura o nota di rinvio normativo nel testo della versione'
				];
				for (let idx = 0; idx < snippets.length; idx++) {
					candidates.push({
						source_article: v.source_article,
						source_version_id: v.id,
						source_version_label: v.version_label,
						family: 'REFERENCE',
						type: isLlmAnalyzed ? 'NO_RELATIONS_FOUND' : 'HEURISTIC_CANDIDATE',
						object_kind: isLlmAnalyzed ? 'EMPTY_AI_RESULT' : 'CANDIDATE',
						is_unconfirmed_by_llm: isLlmAnalyzed,
						source_evidence: snippets[idx],
						target: {
							raw_text: isLlmAnalyzed ? 'Rinvio regex non confermato da AI Engine' : `Rinvio normativo #${idx + 1} (in attesa di estrazione formale AI)`,
							provision: { article: null }
						},
						identification_method: isLlmAnalyzed ? 'OLLAMA_LLM_EMPTY' : 'REGEX_HEURISTIC',
						identification_label: isLlmAnalyzed ? 'Scansione Regex (Non confermato da AI)' : 'Scansione Testuale Automatica',
						confidence_score: Math.round((v.candidate_score || 0.75) * 100)
					});
				}
			}
		}

		return candidates;
	});

	// Synthetic relations for REPEALED articles to ensure they remain visible in gray with a clear notice
	let syntheticRepealedRelations = $derived(
		(articles || [])
			.filter(
				(a: any) =>
					a.status === 'REPEALED' ||
					a.is_repealed ||
					(a.llm_verification && a.llm_verification.is_abrogated)
			)
			.map((a: any) => {
				const repealer =
					a.repealed_by ||
					a.repealing_law ||
					a.llm_verification?.repealing_law_title ||
					'Legge Abrogante';
				return {
					source_article: a.article || (a.numero ? `Art. ${a.numero}` : 'Articolo Abrogato'),
					family: 'AMENDMENT',
					type: 'ABROGATION',
					is_abrogated_transfer: true,
					transfer_note: `Disposizione ABROGATA da ${repealer}. Trasferita e registrata nella scheda Leggi Abroganti.`,
					target: {
						raw_text: repealer,
						provision: { article: a.repealing_article || null }
					},
					identification_method: a.identification_method || 'OLLAMA_LLM_VERIFIED',
					identification_label: a.identification_label || 'Verificato con Ollama'
				};
			})
	);

	// Combined list of relations, references, candidate heuristics and synthetic repealed entries
	let rawAllRelations = $derived([
		...(normativeRelations || []),
		...(normativeReferences || []).map((r: any) => ({
			object_kind: r.object_kind || 'REFERENCE',
			family: r.family || 'REFERENCE',
			type: r.reference_type || r.type || 'GENERIC',
			source_article: r.source_article,
			source_evidence: r.raw_text || r.source_evidence,
			target: {
				raw_text: r.target_act_title || r.target_article || r.target?.raw_text || 'Rinvio normativo',
				provision: { article: r.target_article }
			},
			identification_method: r.identification_method,
			identification_label: r.identification_label
		})),
		...syntheticRepealedRelations,
		...candidateRelations
	]);

	// Strictly deduplicate relations so equivalent ones (e.g. "Art. 5" vs "articolo 5 della legge...") are merged into a single entry
	let allRelations = $derived.by(() => {
		const result: any[] = [];
		const seenKeys = new Set<string>();

		for (const rel of rawAllRelations) {
			const src = String(rel.source_article || '').trim().toLowerCase();
			const fam = String(rel.family || 'REFERENCE').trim().toUpperCase();
			const targetArt = String(
				rel.target?.provision?.article || rel.target_article || rel.target?.raw_text || ''
			).trim().toLowerCase();

			// Extract target article number (e.g. "art. 5" or "articolo 5 della legge..." -> "5")
			const numMatch = targetArt.match(/\b\d+[\w\-]*\b/);
			const numKey = numMatch ? numMatch[0] : targetArt;

			const evKey = String(rel.source_evidence || rel.explanation || rel.target?.raw_text || '').trim().toLowerCase().slice(0, 40);
			const key = `${src}|${fam}|${numKey}|${evKey}`;
			if (!seenKeys.has(key)) {
				seenKeys.add(key);
				result.push(rel);
			} else {
				// If new entry has a cleaner target provision article (e.g. "Art. 5"), enrich existing entry
				const existing = result.find((r) => {
					const exSrc = String(r.source_article || '').trim().toLowerCase();
					const exFam = String(r.family || 'REFERENCE').trim().toUpperCase();
					const exTarget = String(r.target?.provision?.article || r.target_article || r.target?.raw_text || '').trim().toLowerCase();
					const exMatch = exTarget.match(/\b\d+[\w\-]*\b/);
					const exNum = exMatch ? exMatch[0] : exTarget;
					return exSrc === src && exFam === fam && exNum === numKey;
				});
				if (existing && !existing.target?.provision?.article && rel.target?.provision?.article) {
					existing.target = rel.target;
				}
			}
		}

		return result;
	});

	// Global category filter state
	let globalCategoryFilter = $state<string>('ALL');

	let countAll = $derived(allRelations.length);
	let countAbrogations = $derived(
		allRelations.filter(
			(r: any) =>
				r.is_abrogated_transfer ||
				r.family === 'AMENDMENT' ||
				r.type === 'ABROGATION' ||
				r.type === 'REPEAL' ||
				(r.explanation && r.explanation.toLowerCase().includes('abrogat')) ||
				(r.target?.raw_text && r.target.raw_text.toLowerCase().includes('abrogat'))
		).length
	);
	let countReferences = $derived(
		allRelations.filter(
			(r: any) =>
				(r.family === 'REFERENCE' || r.family === 'REFERENCES' || r.type === 'GENERIC' || r.type === 'HEURISTIC_CANDIDATE') &&
				r.type !== 'ABROGATION' &&
				!r.is_abrogated_transfer
		).length
	);
	let countPrecedence = $derived(
		allRelations.filter((r: any) => r.family === 'PRECEDENCE' || r.type === 'DEROGATION').length
	);
	let countApplication = $derived(
		allRelations.filter((r: any) => r.family === 'APPLICATION').length
	);

	let filteredAllRelations = $derived.by(() => {
		if (globalCategoryFilter === 'ALL') return allRelations;
		if (globalCategoryFilter === 'ABROGATIONS') {
			return allRelations.filter(
				(r: any) =>
					r.is_abrogated_transfer ||
					r.family === 'AMENDMENT' ||
					r.type === 'ABROGATION' ||
					r.type === 'REPEAL' ||
					(r.explanation && r.explanation.toLowerCase().includes('abrogat')) ||
					(r.target?.raw_text && r.target.raw_text.toLowerCase().includes('abrogat'))
			);
		}
		if (globalCategoryFilter === 'REFERENCES') {
			return allRelations.filter(
				(r: any) =>
					(r.family === 'REFERENCE' || r.family === 'REFERENCES' || r.type === 'GENERIC' || r.type === 'HEURISTIC_CANDIDATE') &&
					r.type !== 'ABROGATION' &&
					!r.is_abrogated_transfer
			);
		}
		if (globalCategoryFilter === 'PRECEDENCE') {
			return allRelations.filter((r: any) => r.family === 'PRECEDENCE' || r.type === 'DEROGATION');
		}
		if (globalCategoryFilter === 'APPLICATION') {
			return allRelations.filter((r: any) => r.family === 'APPLICATION');
		}
		return allRelations;
	});

	// Group filtered relations by source_article (e.g. "Art. 4", "Art. 3", etc.)
	// Group filtered relations by source_article (e.g. "Art. 4", "Art. 3", etc.)
	let groupedRelations = $derived.by(() => {
		const groups: Record<string, typeof allRelations> = {};

		// 1. Group all existing relations
		for (const rel of filteredAllRelations) {
			const artKey = rel.source_article || 'Disposizione Generica';
			if (!groups[artKey]) {
				groups[artKey] = [];
			}
			groups[artKey].push(rel);
		}

		// 2. Add all LLM-analyzed articles so cards NEVER DISAPPEAR once analyzed (when on ALL filter)
		if (globalCategoryFilter === 'ALL') {
			const llmAnalyzed = taskResult?.llm_analyzed_articles || [];
			for (const artName of llmAnalyzed) {
				if (!groups[artName]) {
					groups[artName] = [];
				}
			}
		}

		// 3. Add currently active bulk article ALWAYS, regardless of category filter, so it NEVER disappears!
		if (bulkJobInfo?.current_article && !groups[bulkJobInfo.current_article]) {
			groups[bulkJobInfo.current_article] = [];
		}

		// 4. Sort groups: ACTIVE ARTICLE ALWAYS AT THE TOP, followed by numerical article order
		return Object.entries(groups)
			.map(([sourceArticle, relations]) => {
				// Group relations by version label/ID
				const verGroupsMap: Record<string, any[]> = {};
				for (const rel of relations) {
					const label = rel.source_version_label || rel.version_label || 'Testo Principale / Vigente';
					if (!verGroupsMap[label]) {
						verGroupsMap[label] = [];
					}
					verGroupsMap[label].push(rel);
				}
				const versionGroups = Object.entries(verGroupsMap).map(([versionLabel, rels]) => ({
					versionLabel,
					relations: rels
				}));

				return {
					sourceArticle,
					relations,
					versionGroups
				};
			})
			.sort((a, b) => {
				const isAActive = isAnalyzingGroup(a.sourceArticle);
				const isBActive = isAnalyzingGroup(b.sourceArticle);
				if (isAActive && !isBActive) return -1;
				if (!isAActive && isBActive) return 1;

				const numA = parseInt(a.sourceArticle.replace(/[^0-9]/g, '')) || 0;
				const numB = parseInt(b.sourceArticle.replace(/[^0-9]/g, '')) || 0;
				return numA - numB;
			});
	});

	let extractionScope = $state<'regex_only' | 'all'>('regex_only');

	let regexRelationsCount = $derived(
		(allRelations || []).filter(
			(r: any) =>
				r.identification_method?.includes('REGEX') ||
				r.identification_method?.includes('HEURISTIC') ||
				r.identification_label?.toLowerCase().includes('regex') ||
				r.identification_label?.toLowerCase().includes('scansione')
		).length
	);

	let allCandidatesCount = $derived.by(() => {
		const sourceArts = new Set((allRelations || []).map((r: any) => r.source_article).filter(Boolean));
		const candArts = (articles || []).filter((a: any) => (a.candidate_score && a.candidate_score >= 0.5) || a.has_candidates || sourceArts.has(a.article));
		return candArts.length > 0 ? candArts.length : articles.length;
	});

	async function extractRelationsWithOllama() {
		if (!selectedModel) return;
		loading = true;
		error = '';
		successMsg = '';

		try {
			const res = await fetch(`${API_BASE}/extract-normative-relations-llm`, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({
					task_id: taskId,
					model: selectedModel,
					only_regex: extractionScope === 'regex_only'
				})
			});

			const resText = await res.text();
			let data: any = {};
			try {
				data = JSON.parse(resText);
			} catch (e) {
				data = {};
			}

			if (res.ok) {
				const scopeLabel = extractionScope === 'regex_only' ? 'sui rinvii regex' : 'su tutti gli articoli';
				successMsg = `Estrazione avviata in background ${scopeLabel} con il modello ${selectedModel}!`;
				if (onrefresh) {
					onrefresh();
					setTimeout(onrefresh, 500);
					setTimeout(onrefresh, 1500);
					setTimeout(onrefresh, 3000);
				}
			} else {
				error = data.detail || data.error || 'Errore durante l\'estrazione con Ollama.';
			}
		} catch (e: any) {
			error = e.message || 'Errore di connessione con la CLI backend.';
		} finally {
			loading = false;
		}
	}

	function getFamilyBadgeVariant(family?: string): 'red' | 'amber' | 'green' | 'purple' | 'stone' {
		switch (family?.toUpperCase()) {
			case 'REFERENCE':
				return 'purple';
			case 'APPLICATION':
				return 'purple';
			case 'PRECEDENCE':
				return 'red';
			case 'CONDITION':
				return 'amber';
			case 'AMENDMENT':
				return 'green';
			default:
				return 'stone';
		}
	}

	let isAnalyzingGroup = $derived((sourceArt: string) => {
		if (!sourceArt) return false;
		const curBulk = bulkJobInfo?.current_article;
		if (curBulk) {
			const s1 = String(sourceArt).toLowerCase().replace(/[^a-z0-9]/g, '');
			const s2 = String(curBulk).toLowerCase().replace(/[^a-z0-9]/g, '');
			if (s1 === s2 || s1.includes(s2) || s2.includes(s1)) return true;
		}
		if (taskResult?.active_llm_jobs?.[sourceArt]?.status === 'IN_PROGRESS') return true;
		return false;
	});

	let confirmDeleteModal = $state<{ show: boolean; sourceArticle: string; targetRaw: string; sourceEvidence?: string; family?: string } | null>(null);

	function requestDeleteRelation(sourceArticle: string, targetRaw: string, sourceEvidence?: string, family?: string) {
		confirmDeleteModal = {
			show: true,
			sourceArticle,
			targetRaw,
			sourceEvidence,
			family
		};
	}

	async function confirmDeleteRelation() {
		if (!confirmDeleteModal) return;
		const { sourceArticle, targetRaw, sourceEvidence, family } = confirmDeleteModal;
		confirmDeleteModal = null;
		try {
			await fetch(`${API_BASE}/delete-normative-relation`, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({
					task_id: taskId,
					source_article: sourceArticle,
					target_raw: targetRaw,
					source_evidence: sourceEvidence,
					family: family
				})
			});
			if (onrefresh) onrefresh();
		} catch (e) {
			console.error('Error deleting relation:', e);
		}
	}

	let showAddModal = $state(false);
	let addSourceArticle = $state('');
	let addSelectedVersionId = $state('');
	let addTargetText = $state('');
	let addFamily = $state('REFERENCE');
	let addEvidence = $state('');

	let currentArticleObj = $derived(
		(articles || []).find((a: any) => 
			a.article === addSourceArticle || a.id === addSourceArticle || `Art. ${a.numero}` === addSourceArticle
		)
	);

	let currentArticleVersions = $derived(
		(taskResult?.article_versions || []).filter((v: any) => {
			const artName = String(addSourceArticle || '').toLowerCase().replace(/[^a-z0-9]/g, '');
			const vArt1 = String(v.article_id || '').toLowerCase().replace(/[^a-z0-9]/g, '');
			const vArt2 = String(v.source_article || '').toLowerCase().replace(/[^a-z0-9]/g, '');
			return vArt1 === artName || vArt2 === artName || vArt1.includes(artName) || artName.includes(vArt1);
		})
	);

	let selectedVersionObj = $derived.by(() => {
		if (addSelectedVersionId && currentArticleVersions.length > 0) {
			const found = currentArticleVersions.find((v: any) => String(v.id || v.version_date || v.date) === String(addSelectedVersionId));
			if (found) return found;
		}
		return currentArticleVersions[currentArticleVersions.length - 1] || currentArticleObj;
	});

	let addArticleText = $derived(
		selectedVersionObj?.text || currentArticleObj?.text || 'Nessun testo disponibile per l\'articolo selezionato.'
	);

	function handleTextSelection() {
		const sel = window.getSelection();
		if (sel) {
			const text = sel.toString().trim();
			if (text && text.length >= 2) {
				addEvidence = text;
			}
		}
	}

	function openAddModal(sourceArt: string = '') {
		addSourceArticle = sourceArt || (articles[0]?.article || 'Art. 1');
		addSelectedVersionId = '';
		addTargetText = '';
		addEvidence = '';
		showAddModal = true;
	}

	async function submitAddRelation() {
		if (!addSourceArticle || !addTargetText) return;
		try {
			await fetch(`${API_BASE}/add-normative-relation`, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({
					task_id: taskId,
					source_article: addSourceArticle,
					target_text: addTargetText,
					family: addFamily,
					evidence: addEvidence
				})
			});
			showAddModal = false;
			addTargetText = '';
			addEvidence = '';
			if (onrefresh) onrefresh();
		} catch (e) {
			console.error('Error adding relation:', e);
		}
	}

	let showEditModal = $state(false);
	let editSourceArticle = $state('');
	let editOriginalTargetRaw = $state('');
	let editOriginalEvidence = $state('');
	let editTargetText = $state('');
	let editFamily = $state('REFERENCE');
	let editEvidence = $state('');
	let editNote = $state('');

	let editArticleText = $derived(
		getArticleText(editSourceArticle) || 'Nessun testo disponibile per l\'articolo selezionato.'
	);

	function handleEditTextSelection() {
		const sel = window.getSelection();
		if (sel) {
			const text = sel.toString().trim();
			if (text && text.length >= 2) {
				editEvidence = text;
			}
		}
	}

	let showHistoryModal = $state(false);
	let historyRelation = $state<any>(null);

	function openEditModal(sourceArt: string, rel: any) {
		editSourceArticle = sourceArt;
		editOriginalTargetRaw = rel.target?.provision?.article || rel.target?.raw_text || rel.target_article || '';
		editOriginalEvidence = rel.source_evidence || '';
		editTargetText = editOriginalTargetRaw;
		editFamily = rel.family || 'REFERENCE';
		editEvidence = editOriginalEvidence;
		editNote = '';
		showEditModal = true;
	}

	async function submitEditRelation() {
		if (!editSourceArticle || !editTargetText) return;
		try {
			await fetch(`${API_BASE}/update-normative-relation`, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({
					task_id: taskId,
					source_article: editSourceArticle,
					original_target_raw: editOriginalTargetRaw,
					original_source_evidence: editOriginalEvidence,
					target_text: editTargetText,
					family: editFamily,
					evidence: editEvidence,
					note: editNote
				})
			});
			showEditModal = false;
			if (onrefresh) onrefresh();
		} catch (e) {
			console.error('Error updating relation:', e);
		}
	}

	function openHistoryModal(rel: any) {
		historyRelation = rel;
		showHistoryModal = true;
	}

	let liveChatActiveTab = $state<'chat' | 'prompt'>('chat');
	let promptCopied = $state(false);

	const FULL_SYSTEM_PROMPT_TEXT = `Sei un componente di estrazione strutturata di un sistema di rappresentazione della normativa italiana.

Il tuo compito e' identificare ESCLUSIVAMENTE le relazioni esplicitamente espresse nel testo fornito tra la disposizione corrente e altre disposizioni, atti normativi o classi di norme.

Non devi interpretare il diritto oltre quanto necessario per classificare linguisticamente la relazione.

Non devi:
- inventare riferimenti;
- completare citazioni mancanti usando conoscenza esterna;
- identificare leggi non nominate dal testo;
- inferire conflitti normativi non espressi;
- stabilire la vigenza delle disposizioni;
- inventare identificativi;
- risolvere riferimenti aperti;
- trasformare condizioni fattuali in riferimenti normativi.

Devi utilizzare esclusivamente il testo e il contesto forniti nell'input.
Una relazione deve essere prodotta soltanto quando esiste evidenza testuale sufficiente.

REGOLE TASSATIVE DI ESCLUSIONE PER PRINCIPI GENERALI E DEFINIZIONI ASTRATTE:
- NON ESTRARRE MAI relazioni di tipo ABROGATION o AMENDMENT per disposizioni che enunciano principi generali del diritto, regole di ermeneutica o norme astratte sulla vigenza delle leggi (ad esempio: "Le leggi non sono abrogate che da leggi posteriori...", "L'abrogazione non ha effetto retroattivo...", "Le norme penali non si applicano oltre i casi...").
- Un'abrogazione (ABROGATION / AMENDMENT) DEVE ESSERE ESTRATTA SOLO QUANDO L'ATTO INDIVIDUA IN MODO SPECIFICO E PUNTUALE UN ATTO NORMATIVO O UN ARTICOLO CONCRETO DA ABROGARE (es. "L'articolo 5 della legge 10/1990 è abrogato", "Il R.D. 262/1942 art. 12 è soppresso").
- Espressioni generiche quali "leggi anteriori", "leggi precedenti", "norme generali", "leggi posteriori" o "altre leggi" NON DEVONO MAI ESSERE ESTRATTE COME TARGET DI ABROGAZIONE. In assenza di un atto o articolo specifico, restituisci "relations": [].

REGOLE FONDAMENTALI DI ESTRAZIONE MULTIPLA E BILATERALE PER ARTICOLO:
1. Analizza l'INTERO testo dell'articolo fornito ed estrai TUTTE le relazioni, i rinvii normativi e le clausole di abrogazione in UN'UNICA RISPOSTA.
2. ESTRAZIONE MULTIPLA DI ABROGAZIONI: Se la disposizione abroga 2 o più articoli distinti (es. "sono abrogati gli articoli 2, 3, 5 e 12"), DEVI CREARE UNA RELAZIONE SEPARATA per ogni singolo articolo abrogato.
3. ESTRAZIONE BILATERALE:
   - SE L'ARTICOLO ABROGA ALTRE NORME: Estrai relazioni di tipo EFFECT + AMENDMENT / ABROGATION in cui source_article e' l'articolo corrente e target.provision.article e' l'articolo abrogato.
   - SE L'ARTICOLO E' EGLI STESSO ABROGATO: Estrai una relazione di tipo EFFECT + AMENDMENT / ABROGATION specificando l'atto e l'articolo abrogante in target.

TASSONOMIA & FAMIGLIE:
- REFERENCE (GENERIC, DEFINITION, PROCEDURAL, CRITERIA)
- APPLICATION (DIRECT, COMPATIBLE, RESIDUAL, ADAPTED)
- PRECEDENCE (EXCEPTION, DEROGATION, WITHOUT_PREJUDICE, EXCLUSION)
- CONDITION (CASES, REQUIREMENTS, LIMIT, SUBJECT_TO)
- AMENDMENT / EFFECT (ABROGATION, REPLACEMENT, MODIFICATION, INSERTION, DELETION, EXTENSION)
- DOCUMENTARY (EDITORIAL_NOTE, PUBLICATION_NOTICE)

OUTPUT SCHEMA (JSON):
{
  "relations": [
    {
      "object_kind": "REFERENCE",
      "family": "PRECEDENCE",
      "type": "DEROGATION",
      "source_evidence": "in deroga all'articolo 5 della legge 123/2020",
      "target": {
        "raw_text": "articolo 5 della legge 123/2020",
        "scope": "EXTERNAL",
        "target_type": "ARTICLE",
        "provision": { "article": "Art. 5" }
      }
    }
  ]
}`;

	function openLiveChatDrawer(articleName: string = '') {
		liveChatArticle = articleName || bulkJobInfo?.current_article || '';
		const artObj = (articles || []).find((a: any) =>
			a.article === liveChatArticle || a.id === liveChatArticle || `Art. ${a.numero}` === liveChatArticle
		);
		liveChatArticleText = artObj?.text || 'Testo articolo in fase di elaborazione...';
		liveChatActiveTab = 'chat';
		showLiveChatDrawer = true;
	}

	function copySystemPrompt() {
		navigator.clipboard.writeText(FULL_SYSTEM_PROMPT_TEXT);
		promptCopied = true;
		setTimeout(() => (promptCopied = false), 2000);
	}
</script>

<div class="space-y-4">
	<!-- Info Box + Ollama Launcher -->
	<div class="p-4 rounded-2xl bg-[#FAF6F0] border border-[#E7DFD5] space-y-3.5">
		<!-- Top Section: Title & Description -->
		<div>
			<div class="flex items-center gap-2 text-[#7A2222] font-bold text-xs font-display">
				<Link2 class="w-4 h-4 text-[#7A2222] shrink-0" />
				<span>Relazioni Normative & Grafo dei Rinvii (Tassonomia a 5 Famiglie)</span>
			</div>
			<p class="text-xs text-[#57534E] leading-relaxed font-serif mt-1">
				Rappresentazione formale dei rinvii: <strong>REFERENCE</strong> (rinvii), <strong>APPLICATION</strong> (applicazione), <strong>PRECEDENCE</strong> (deroghe/eccezioni), <strong>CONDITION</strong> (condizioni) ed <strong>AMENDMENT</strong> (modifiche).
			</p>
		</div>

		<!-- Bottom Section: Controls Bar (Uno sotto l'altro) -->
		{#if ollamaActive}
			<div class="pt-2 border-t border-[#E7DFD5] flex items-center gap-2 flex-wrap">
				<select
					bind:value={selectedModel}
					class="bg-white border border-[#E7DFD5] rounded-xl px-3 py-1.5 text-xs text-[#1C1917] font-mono font-bold focus:outline-none focus:border-[#7A2222] shadow-2xs cursor-pointer"
				>
					{#each models as m}
						<option value={m}>{m}</option>
					{/each}
				</select>

				<select
					bind:value={extractionScope}
					class="bg-white border border-[#E7DFD5] rounded-xl px-3 py-1.5 text-xs text-[#7A2222] font-bold focus:outline-none focus:border-[#7A2222] shadow-2xs cursor-pointer"
				>
					<option value="regex_only">⚡ Solo Rinvii Regex ({regexRelationsCount})</option>
					<option value="all">🔄 Tutti gli Articoli ({allCandidatesCount})</option>
				</select>

				<button
					type="button"
					onclick={extractRelationsWithOllama}
					disabled={loading || isBulkJobRunning || !selectedModel}
					class="px-4 py-1.5 bg-[#7A2222] text-white text-xs font-bold rounded-xl hover:bg-[#631B1B] disabled:opacity-50 transition-colors shadow-2xs inline-flex items-center gap-1.5 cursor-pointer active:scale-95"
				>
					{#if loading || isBulkJobRunning}
						<RefreshCw class="w-3.5 h-3.5 animate-spin text-amber-300" />
						Analisi in corso...
					{:else}
						<span class="text-xs">🤖</span>
						Categorizza con AI
					{/if}
				</button>

				<button
					type="button"
					onclick={() => openAddModal()}
					class="px-3.5 py-1.5 bg-emerald-700 hover:bg-emerald-800 text-white font-bold rounded-xl text-xs transition-colors shadow-2xs inline-flex items-center gap-1.5 cursor-pointer active:scale-95 shrink-0"
				>
					<Plus class="w-3.5 h-3.5" />
					Aggiungi Riferimento
				</button>
			</div>
		{/if}
	</div>

		<!-- Visual Progress Bar & Terminal Logs Streaming -->
		{#if isBulkJobRunning || isBulkJobStale || isBulkJobStopped}
			{@const currentIdx = bulkJobInfo?.current || 1}
			{@const totalCount = bulkJobInfo?.total || candidateArticlesCount || 1}
			{@const percentProgress = Math.min(100, Math.max(0, Math.round((currentIdx / totalCount) * 100)))}

			<div class="p-4 rounded-2xl bg-amber-50/70 border border-amber-200 space-y-3 shadow-2xs">
				<div class="flex items-center justify-between gap-3 text-xs font-bold">
					<div class="flex items-center gap-2 text-[#7A2222]">
						<span class="inline-block w-2.5 h-2.5 rounded-full bg-[#7A2222] {isBulkJobRunning ? 'animate-ping' : ''}"></span>
						<span>🤖 Analisi Rinvii con AI ({selectedModel})</span>
					</div>
					<div class="flex items-center gap-2 font-mono text-[#78716C]">
						<span>{currentIdx} / {totalCount} Articoli</span>
						<span class="px-2.5 py-0.5 rounded-lg bg-[#7A2222] text-white text-[11px] font-bold">{percentProgress}%</span>
					</div>
				</div>

				<!-- Barra di Avanzamento Dinamica (Percentuale Visiva) -->
				<div class="w-full bg-[#E7DFD5] rounded-full h-3 overflow-hidden p-0.5 border border-[#E7DFD5]">
					<div
						class="bg-gradient-to-r from-[#7A2222] to-amber-700 h-full rounded-full transition-all duration-500 shadow-2xs"
						style="width: {percentProgress}%"
					></div>
				</div>

				<!-- Terminal Log in Tempo Reale -->
				<div class="mt-2 bg-[#1C1917] rounded-xl p-3 border border-stone-800 text-[11px] font-mono text-emerald-400 leading-relaxed max-h-36 overflow-y-auto shadow-inner select-text">
					<div class="flex items-center justify-between text-[10px] text-stone-400 font-sans border-b border-stone-800 pb-1 mb-1.5 font-bold uppercase tracking-wider">
						<span>Terminal Log in Tempo Reale (AI Engine)</span>
						<span class="flex items-center gap-1.5 text-amber-300">
							<span class="w-2 h-2 rounded-full bg-amber-400 animate-ping"></span>
							In elaborazione: {bulkJobInfo?.current_article || 'Analisi'} ({Math.max(0, Math.floor((now - lastUpdatedTimeMs) / 1000))}s / 180s)
						</span>
					</div>
					<pre class="whitespace-pre-wrap font-mono text-[11px] text-emerald-400">{taskResult?.logs || `[${new Date().toLocaleTimeString()}] 🤖 AI Engine (${selectedModel}): Avvio analisi rinvii...`}
⏱️ In elaborazione su {bulkJobInfo?.current_article || 'Articolo'} ({Math.max(0, Math.floor((now - lastUpdatedTimeMs) / 1000))}s trascorsi / max 180s)...</pre>
				</div>
			</div>
		{/if}

		{#if isBulkJobStale}
			<div class="p-3.5 bg-amber-100 border border-amber-400 rounded-xl text-xs text-amber-950 flex items-center justify-between shadow-xs">
				<span class="flex items-center gap-2 font-medium">
					<AlertTriangle class="w-4 h-4 text-amber-800 shrink-0" />
					⚠️ Analisi con AI in stallo su <strong>{bulkJobInfo?.stale_article || bulkJobInfo?.current_article || 'Articolo'}</strong> (nessuna risposta da >{Math.floor((now - lastUpdatedTimeMs) / 1000)}s / 180s max).
				</span>
				<div class="flex items-center gap-2 shrink-0">
					<button
						type="button"
						onclick={extractRelationsWithOllama}
						class="px-3.5 py-1.5 bg-amber-700 hover:bg-amber-800 text-white font-bold rounded-xl text-xs transition-all shadow-2xs cursor-pointer active:scale-95 inline-flex items-center gap-1.5"
					>
						<Play class="w-3.5 h-3.5" />
						▶️ Riprendi Analisi
					</button>
					<button
						type="button"
						onclick={stopLlmJobs}
						class="px-3.5 py-1.5 bg-rose-700 hover:bg-rose-800 text-white font-bold rounded-xl text-xs transition-all shadow-2xs cursor-pointer active:scale-95 inline-flex items-center gap-1.5"
					>
						⏹️ Ferma Job
					</button>
				</div>
			</div>
		{:else if loading || isBulkJobRunning}
			<div class="p-3.5 bg-amber-50 border border-amber-300 rounded-xl text-xs text-amber-950 flex items-center justify-between shadow-2xs">
				<span class="flex items-center gap-2 font-medium">
					<span class="inline-block w-2.5 h-2.5 rounded-full bg-amber-600 animate-ping shrink-0"></span>
					🤖 Analisi rinvii con AI in corso in background ({bulkJobInfo?.current || 1}/{bulkJobInfo?.total || candidateArticlesCount})...
				</span>
				<button
					type="button"
					onclick={stopLlmJobs}
					class="px-3.5 py-1.5 bg-rose-700 hover:bg-rose-800 text-white font-bold rounded-xl text-xs transition-all shadow-2xs cursor-pointer active:scale-95 shrink-0"
				>
					⏹️ Interrompi Analisi
				</button>
			</div>
		{:else if isBulkJobStopped}
			<div class="p-3.5 bg-rose-50 border border-rose-300 rounded-xl text-xs text-rose-950 flex items-center justify-between shadow-2xs">
				<span class="flex items-center gap-2 font-medium">
					<AlertTriangle class="w-4 h-4 text-rose-700 shrink-0" />
					⚠️ Analisi LLM interrotta dall'utente.
				</span>
				<button
					type="button"
					onclick={extractRelationsWithOllama}
					class="px-3.5 py-1.5 bg-amber-600 hover:bg-amber-700 text-white font-bold rounded-xl text-xs transition-all shadow-2xs cursor-pointer active:scale-95 shrink-0"
				>
					▶️ Riprendi Analisi
				</button>
			</div>
		{/if}

		{#if error}
			<div class="p-3 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-800 flex items-center gap-2">
				<AlertTriangle class="w-4 h-4 text-rose-600 shrink-0" />
				<span>{error}</span>
			</div>
		{/if}

		{#if successMsg}
			<div class="p-3 bg-emerald-50 border border-emerald-200 rounded-xl text-xs text-emerald-800 flex items-center gap-2">
				<CheckCircle2 class="w-4 h-4 text-emerald-600 shrink-0" />
				<span>{successMsg}</span>
			</div>
		{/if}
	</div>

	<!-- Single Global Category Filter Bar for All Articles -->
	<div class="flex items-center gap-2 overflow-x-auto pb-2 border-b border-[#E7DFD5] text-xs font-semibold">
		<button
			onclick={() => (globalCategoryFilter = 'ALL')}
			class="px-3.5 py-1.5 rounded-xl border transition-all flex items-center gap-1.5 cursor-pointer
				{globalCategoryFilter === 'ALL' ? 'bg-[#7A2222] text-white border-[#7A2222] shadow-2xs' : 'bg-white text-[#57534E] border-[#E7DFD5] hover:bg-[#F5EBE6]'}"
		>
			<Scale class="w-3.5 h-3.5" /> TUTTI ({countAll})
		</button>

		<button
			onclick={() => (globalCategoryFilter = 'ABROGATIONS')}
			class="px-3.5 py-1.5 rounded-xl border transition-all flex items-center gap-1.5 cursor-pointer
				{globalCategoryFilter === 'ABROGATIONS' ? 'bg-rose-800 text-white border-rose-800 shadow-2xs' : 'bg-rose-50 text-rose-900 border-rose-200 hover:bg-rose-100'}"
		>
			<ShieldAlert class="w-3.5 h-3.5 text-rose-700" /> Abrogazioni & Modifiche ({countAbrogations})
		</button>

		<button
			onclick={() => (globalCategoryFilter = 'REFERENCES')}
			class="px-3.5 py-1.5 rounded-xl border transition-all flex items-center gap-1.5 cursor-pointer
				{globalCategoryFilter === 'REFERENCES' ? 'bg-sky-800 text-white border-sky-800 shadow-2xs' : 'bg-sky-50 text-sky-900 border-sky-200 hover:bg-sky-100'}"
		>
			<FileText class="w-3.5 h-3.5 text-sky-700" /> Rinvii & Citazioni ({countReferences})
		</button>

		<button
			onclick={() => (globalCategoryFilter = 'PRECEDENCE')}
			class="px-3.5 py-1.5 rounded-xl border transition-all flex items-center gap-1.5 cursor-pointer
				{globalCategoryFilter === 'PRECEDENCE' ? 'bg-amber-800 text-white border-amber-800 shadow-2xs' : 'bg-amber-50 text-amber-900 border-amber-200 hover:bg-amber-100'}"
		>
			<Landmark class="w-3.5 h-3.5 text-amber-700" /> Precedenze & Deroghe ({countPrecedence})
		</button>

		<button
			onclick={() => (globalCategoryFilter = 'APPLICATION')}
			class="px-3.5 py-1.5 rounded-xl border transition-all flex items-center gap-1.5 cursor-pointer
				{globalCategoryFilter === 'APPLICATION' ? 'bg-purple-800 text-white border-purple-800 shadow-2xs' : 'bg-purple-50 text-purple-900 border-purple-200 hover:bg-purple-100'}"
		>
			<BookOpen class="w-3.5 h-3.5 text-purple-700" /> Applicazioni ({countApplication})
		</button>
	</div>

	<!-- Relations List Grouped by Source Article -->
	{#if groupedRelations.length === 0}
		<div class="p-6 bg-[#FAF6F0] rounded-2xl border border-[#E7DFD5] text-center space-y-4">
			<div class="inline-flex items-center justify-center w-10 h-10 rounded-xl bg-amber-100 text-amber-900 border border-amber-300">
				<Sparkles class="w-5 h-5 text-amber-800" />
			</div>
			<div class="space-y-1">
				<h4 class="text-xs font-bold text-[#1C1917]">Estrazione Rinvii Normativi non ancora eseguita</h4>
				<p class="text-xs text-[#57534E] max-w-md mx-auto leading-relaxed">
					L'algoritmo euristico ha identificato le disposizioni con probabilità di rinvii.
					{#if ollamaActive}
						Fai clic sul pulsante in basso per eseguire l'estrazione automatica delle relazioni con il prompt ufficiale di Ollama.
					{:else}
						Configura un servizio Ollama attivo nelle impostazioni workspace per estrarre automaticamente il grafo dei rinvii.
					{/if}
				</p>
			</div>

			{#if ollamaActive && (articles || []).length > 0}
				<button
					onclick={extractRelationsWithOllama}
					disabled={loading || models.length === 0}
					class="px-4 py-2 bg-[#7A2222] text-white text-xs font-bold rounded-xl hover:bg-[#631B1B] shadow-2xs inline-flex items-center gap-2 cursor-pointer transition-all active:scale-95 disabled:opacity-50"
				>
					{#if loading}
						<RefreshCw class="w-3.5 h-3.5 animate-spin" />
						Estrazione in corso...
					{:else}
						<span class="text-sm">🤖</span>
						Categorizza con AI Ora
					{/if}
				</button>
			{/if}
		</div>
	{:else}
		<div class="space-y-6">
			{#each groupedRelations as group}
				{@const currentMode = articleViewModes[group.sourceArticle] || 'detailed'}
				{@const isBeingAnalyzed = isAnalyzingGroup(group.sourceArticle)}
				{@const versions = getArticleVersions(group.sourceArticle)}
				{@const selectedVerId = selectedArticleVersions[group.sourceArticle]}
				{@const artText = getArticleText(group.sourceArticle, selectedVerId)}

				<div class="p-5 rounded-2xl transition-all duration-500 relative overflow-hidden space-y-4
					{isBeingAnalyzed ? 'bg-gradient-to-br from-purple-50/90 via-white to-purple-50/60 border-2 border-purple-500 shadow-2xl ring-4 ring-purple-400/30' : 'bg-white border border-[#E7DFD5] shadow-xs'}"
				>
					<!-- Continuous Infinite Background Loading Bar / Shimmer -->
					{#if isBeingAnalyzed}
						<div class="absolute inset-x-0 top-0 h-1.5 bg-purple-100 overflow-hidden">
							<div class="h-full bg-gradient-to-r from-purple-500 via-pink-500 to-purple-600 animate-loading-slide"></div>
						</div>
					{/if}

					<!-- Highlighted Banner when AI Engine is currently analyzing this article -->
					{#if isBeingAnalyzed}
						<div class="p-3 rounded-xl bg-gradient-to-r from-purple-700 via-purple-600 to-indigo-700 text-white font-bold text-xs flex items-center justify-between shadow-md animate-pulse">
							<span class="flex items-center gap-2">
								<span class="inline-block w-2.5 h-2.5 rounded-full bg-emerald-400 animate-ping"></span>
								🤖 L'AI Engine sta analizzando questo articolo in particolare ({group.sourceArticle})...
							</span>
							<div class="flex items-center gap-2">
								<span class="text-[10px] font-mono bg-purple-900/60 px-2.5 py-1 rounded-lg border border-purple-400/40 text-purple-200">
									IN ELABORAZIONE AI ({Math.max(0, Math.floor((now - lastUpdatedTimeMs) / 1000))}s)
								</span>
								<button
									type="button"
									onclick={() => openLiveChatDrawer(group.sourceArticle)}
									class="px-3 py-1 bg-white text-purple-950 font-bold rounded-lg text-xs hover:bg-purple-100 transition-all shadow-sm inline-flex items-center gap-1.5 cursor-pointer active:scale-95 border border-purple-300"
								>
									<MessageSquare class="w-3.5 h-3.5 text-purple-700" />
									💬 Chat Live AI
								</button>
							</div>
						</div>
					{/if}

					<!-- 2-COLUMN LAYOUT FOR ARTICLE -->
					<div class="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
						<!-- LEFT COLUMN: CITAZIONE IN ALTO, TESTO CON SELETTORE E BOTTONE ESPANDI SOTTO -->
						<div class="lg:col-span-5 space-y-4">
							<!-- 1. IN ALTO: La Citazione & Action Header (spostata a sinistra!) -->
							<div class="p-3.5 rounded-xl bg-white border border-[#E7DFD5] shadow-2xs space-y-3">
								<div class="flex items-center justify-between gap-3 flex-wrap">
									<div class="flex items-center gap-2.5">
										<span class="px-3 py-1 text-xs font-mono font-bold rounded-lg bg-[#7A2222] text-white shadow-2xs">
											📌 {group.sourceArticle}
										</span>
										<div>
											<span class="text-xs font-bold text-[#1C1917] block">
												{getArticleObject(group.sourceArticle)?.rubrica ? `${group.sourceArticle} - ${getArticleObject(group.sourceArticle).rubrica}` : `Disposizione ${group.sourceArticle}`}
											</span>
											<span class="text-[11px] text-[#78716C] font-medium">
												{group.relations.length} {group.relations.length === 1 ? 'Rinvio Normativo Rilevato' : 'Rinvii Normativi Rilevati'}
											</span>
										</div>
									</div>

									<div class="flex items-center gap-2.5 shrink-0">
										<!-- Per-Article Icon View Switcher: Lista Dettagliata & Audit Log -->
										<div class="inline-flex p-1 bg-[#FAF6F0] rounded-xl border border-[#E7DFD5] shadow-2xs">
											<button
												onclick={() => articleViewModes[group.sourceArticle] = 'detailed'}
												title="Visualizza Lista Dettagliata Rinvii"
												class="p-1.5 rounded-lg transition-all cursor-pointer {currentMode === 'detailed' ? 'bg-[#7A2222] text-white shadow-2xs' : 'text-[#78716C] hover:text-[#1C1917] hover:bg-[#F5EBE6]'}"
											>
												<List class="w-4 h-4" />
											</button>
											<button
												onclick={() => articleViewModes[group.sourceArticle] = 'history'}
												title="Visualizza Registro & Audit Log Analisi Articolo"
												class="p-1.5 rounded-lg transition-all cursor-pointer {currentMode === 'history' ? 'bg-purple-800 text-white shadow-2xs' : 'text-[#78716C] hover:text-[#1C1917] hover:bg-[#F5EBE6]'}"
											>
												<History class="w-4 h-4" />
											</button>
										</div>

										{#if ollamaActive}
											<button
												onclick={(e) => ondoublecheckllm?.(taskId, group.sourceArticle, group.sourceArticle, e)}
												class="px-2.5 py-1.5 text-xs font-bold rounded-xl bg-purple-100 text-purple-950 border border-purple-300 hover:bg-purple-200 transition-colors inline-flex items-center gap-1.5 cursor-pointer shadow-2xs active:scale-95 shrink-0"
											>
												🤖 Analizza {group.sourceArticle} con AI
											</button>
										{/if}
									</div>
								</div>
							</div>

							<!-- 2. SOTTO: Testo dell'articolo (con versione e opzione espandi) -->
							<div class="bg-[#FAF6F0] p-4 rounded-xl border border-[#E7DFD5] shadow-2xs space-y-3">
								<div class="flex items-center justify-between gap-2 border-b border-[#E7DFD5] pb-2.5 flex-wrap">
									<span class="font-bold text-[#7A2222] font-serif text-xs flex items-center gap-1.5">
										<BookOpen class="w-4 h-4 text-[#7A2222]" />
										Testo Disposizione ({group.sourceArticle})
									</span>

									{#if versions.length > 1}
										<div class="flex items-center gap-1 font-mono text-[11px] bg-white px-2 py-0.5 rounded-lg border border-purple-300 shadow-2xs max-w-full overflow-hidden shrink-0">
											<Clock class="w-3.5 h-3.5 text-purple-700 shrink-0" />
											<span class="text-[10px] text-purple-900 font-bold shrink-0">Versione:</span>
											<select
												value={selectedVerId || String(versions[versions.length - 1].id || versions[versions.length - 1].version_date || versions[versions.length - 1].date)}
												onchange={(e) => (selectedArticleVersions[group.sourceArticle] = e.currentTarget.value)}
												class="bg-transparent text-[10px] font-bold text-purple-950 focus:outline-none cursor-pointer max-w-[130px] sm:max-w-[180px] truncate"
											>
												{#each versions as v, idx}
													<option value={String(v.id || v.version_date || v.date)}>
														{v.version_date || v.date || `Vigente dal ${v.vigore_dal || 'originario'}`} {idx === versions.length - 1 ? '(Vigente)' : '(Precedente)'}
													</option>
												{/each}
											</select>
										</div>
									{/if}
								</div>

								{#if artText}
									{@const showFull = expandedArticleTexts[group.sourceArticle] ?? false}
									{@const snippetText = getAnalyzedTextPortion(group.sourceArticle, selectedVerId, artText)}
									<div class="space-y-2">
										<div class="font-serif text-[#1C1917] leading-relaxed text-xs select-text bg-white p-3.5 rounded-lg border border-[#E7DFD5] max-h-[450px] overflow-y-auto whitespace-pre-wrap font-sans shadow-2xs">
											{#if showFull}
												"{artText}"
											{:else}
												{snippetText}
											{/if}
										</div>
										<div class="flex justify-end">
											<button
												type="button"
												onclick={() => (expandedArticleTexts[group.sourceArticle] = !showFull)}
												class="px-2.5 py-1 text-[10px] font-bold rounded-lg bg-white border border-[#E7DFD5] text-[#57534E] hover:text-[#7A2222] hover:bg-[#F5EBE6] transition-colors cursor-pointer"
											>
												{showFull ? '▼ Mostra solo porzione analizzata' : '▲ Espandi testo completo'}
											</button>
										</div>
									</div>
								{:else}
									<div class="p-4 bg-white rounded-lg border border-[#E7DFD5] text-xs text-stone-500 italic">
										Testo della disposizione non disponibile.
									</div>
								{/if}
							</div>
						</div>

						<!-- RIGHT COLUMN: SOTTO LO STORICO DELLE ANALISI FATTE CON I POSSIBILI RIMANDI -->
						<div class="lg:col-span-7 space-y-4">
							<div class="p-4 rounded-xl bg-white border border-[#E7DFD5] shadow-2xs space-y-4">
								<h4 class="text-xs font-extrabold uppercase tracking-wider text-[#78716C] flex items-center gap-2 pb-2 border-b border-stone-200">
									<History class="w-4 h-4 text-purple-700" />
									Storico Analisi & Rimandi Normativi Rilevati
								</h4>

								<!-- EMPTY RELATIONS STATE FOR ANALYZED ARTICLE CARD -->
								{#if group.relations.length === 0}
									<div class="p-4 bg-stone-100/90 border border-stone-300 rounded-xl text-stone-700 text-xs flex items-center justify-between shadow-2xs">
										<div class="flex items-center gap-2">
											<span class="px-2 py-0.5 rounded bg-stone-200 text-stone-800 font-bold text-[11px]">
												🤖 Scansione AI Completata
											</span>
											<span>
												L'AI Engine ha analizzato <strong>{group.sourceArticle}</strong> e non ha riscontrato rinvii normativi espliciti.
											</span>
										</div>
										{#if ollamaActive}
											<button
												onclick={(e) => ondoublecheckllm?.(taskId, group.sourceArticle, group.sourceArticle, e)}
												class="px-3 py-1 text-xs font-bold rounded-lg bg-stone-200 hover:bg-stone-300 text-stone-900 transition-all cursor-pointer active:scale-95 shrink-0"
											>
												🔄 Rianalizza {group.sourceArticle}
											</button>
										{/if}
									</div>
								{/if}

								<!-- VISTA DETTAGLIATA PER L'ARTICOLO (Se currentMode === 'detailed') -->
								{#if currentMode === 'detailed'}
									<div class="space-y-6 animate-in fade-in">
										{#each group.versionGroups as verGroup}
											<div class="space-y-3">
												<!-- Version Group Divider / Header -->
												<div class="flex items-center gap-2 pb-1.5 border-b border-stone-200">
													<Clock class="w-3.5 h-3.5 text-purple-700" />
													<span class="text-xs font-extrabold text-purple-950 bg-purple-50 px-2 py-0.5 rounded-lg border border-purple-200 font-mono shadow-3xs">
														{verGroup.versionLabel}
													</span>
													<span class="text-[10px] text-stone-500 font-mono font-bold">
														({verGroup.relations.length} {verGroup.relations.length === 1 ? 'rinvio' : 'rinvii'})
													</span>
												</div>

												<div class="space-y-3 pl-1 sm:pl-2">
													{#each verGroup.relations as rel}
														{@const isLlm = rel.identification_method === 'OLLAMA_LLM_EXTRACTED' || rel.identification_method === 'OLLAMA_LLM_AUTO' || (rel.identification_label && rel.identification_label.toLowerCase().includes('ollama'))}
														{@const isAbrogationRel = rel.is_abrogated_transfer || rel.family === 'AMENDMENT' || rel.type === 'ABROGATION' || (rel.explanation && rel.explanation.toLowerCase().includes('abrogat'))}

														<div class="p-3.5 rounded-xl border space-y-2 text-xs {isAbrogationRel ? 'bg-rose-50/50 border-rose-300' : 'bg-[#FAF6F0] border-[#E7DFD5]'}">
															<div class="flex items-center justify-between gap-2 flex-wrap">
																<div class="flex items-center gap-2 flex-wrap">
																	<Badge variant={getFamilyBadgeVariant(rel.family)}>
																		{rel.family || 'REFERENCE'} / {rel.type || 'GENERIC'}
																		{#if rel.confidence_score || rel.confidence || rel.candidate_score}
																			{@const cVal = Math.round(((rel.confidence_score || rel.confidence || rel.candidate_score || 0.75) <= 1 ? (rel.confidence_score || rel.confidence || rel.candidate_score || 0.75) * 100 : (rel.confidence_score || rel.confidence || rel.candidate_score)))}
																			<span class="ml-1 font-mono font-extrabold text-[10px] px-1 py-0.2 rounded bg-black/10">{cVal}%</span>
																		{/if}
																	</Badge>

																	{#if rel.object_kind === 'EFFECT' || isAbrogationRel}
																		<span class="px-2 py-0.5 text-[10px] font-bold rounded-md bg-rose-100 text-rose-900 border border-rose-300">
																			⚡ NORMATIVE EFFECT / ABROGATION
																		</span>
																	{/if}
																</div>

																<!-- Metodo Badge & Azioni -->
																<div class="flex items-center gap-2 text-[10px] font-mono flex-wrap">
																	{#if rel.source_version_label}
																		<span class="px-2 py-0.5 font-bold bg-[#FAF6F0] text-stone-700 border border-[#E7DFD5] rounded-md font-mono text-[10px]" title="Versione storica dell'articolo analizzata">
																			📄 {rel.source_version_label}
																		</span>
																	{/if}

																	{#if rel.modified_by_human || rel.identification_method === 'AI_GENERATED_HUMAN_MODIFIED'}
																		<span class="px-2 py-0.5 font-bold bg-purple-100 text-purple-950 border border-purple-300 rounded-md">
																			🤖 AI + ✍️ Modificato da Uomo
																		</span>
																	{:else if isLlm}
																		<span class="px-2 py-0.5 font-bold bg-purple-100 text-purple-900 border border-purple-300 rounded-md">
																			🤖 {rel.identification_label || 'Estratto con AI'}
																		</span>
																	{:else if rel.identification_method === 'REGEX_HEURISTIC'}
																		<span class="px-2 py-0.5 font-bold bg-amber-100 text-amber-950 border border-amber-300 rounded-md">
																			⚡ {rel.identification_label}
																		</span>
																	{:else}
																		<span class="px-2 py-0.5 font-bold bg-sky-100 text-sky-900 border border-sky-300 rounded-md">
																			🔍 {rel.identification_label || 'Scansione Testuale Automatica'}
																		</span>
																	{/if}

																	<button
																		type="button"
																		onclick={() => openHistoryModal(rel)}
																		title="Visualizza Registro Storico & Audit Log AI/Uomo"
																		class="p-1 rounded-md text-purple-700 hover:bg-purple-100 transition-colors cursor-pointer"
																	>
																		<History class="w-3.5 h-3.5" />
																	</button>
																	<button
																		type="button"
																		onclick={() => openEditModal(group.sourceArticle, rel)}
																		title="Modifica questo riferimento normativo"
																		class="p-1 rounded-md text-stone-600 hover:text-[#7A2222] hover:bg-stone-200 transition-colors cursor-pointer"
																	>
																		<Pencil class="w-3.5 h-3.5" />
																	</button>
																	<button
																		type="button"
																		onclick={() => requestDeleteRelation(group.sourceArticle, rel.target?.provision?.article || rel.target?.raw_text || rel.target_article || '', rel.source_evidence, rel.family)}
																		title="Elimina questo riferimento"
																		class="p-1 rounded-md text-rose-600 hover:bg-rose-100 transition-colors cursor-pointer"
																	>
																		<Trash2 class="w-3.5 h-3.5" />
																	</button>
																</div>
															</div>

															<!-- Abrogation Info Box -->
															{#if isAbrogationRel}
																<div class="p-2.5 rounded-lg bg-rose-100/70 border border-rose-300 text-rose-950 text-[11px] font-serif space-y-0.5">
																	<strong class="text-rose-900 block font-sans">📌 Disposição Abrogata:</strong>
																	{rel.explanation || rel.source_evidence || `Relazione di abrogazione registrata per questo articolo.`}
																</div>
															{/if}

															<!-- Target Information -->
															<div class="flex items-center gap-2 font-bold text-[#1C1917] flex-wrap pt-0.5">
																<span class="text-[#78716C] font-normal">Target Normativo:</span>
																{#if rel.target?.provision?.article}
																	<span class="px-2 py-0.5 font-mono text-xs font-bold rounded-md bg-[#7A2222] text-white shadow-2xs">
																		🎯 {rel.target.provision.article}
																	</span>
																	{#if rel.target.raw_text && rel.target.raw_text !== rel.target.provision.article}
																		<span class="text-[11px] text-[#78716C] font-normal">({rel.target.raw_text})</span>
																	{/if}
																{:else}
																	<span class="font-display text-[#7A2222] text-xs font-bold">
																		{rel.target?.raw_text || rel.target_article || 'Rinvio Generico'}
																	</span>
																{/if}
															</div>

															<!-- Explanation -->
															{#if rel.explanation}
																<div class="text-[11px] text-[#57534E] leading-relaxed">
																	<strong class="text-[#78716C]">Spiegazione:</strong> {rel.explanation}
																</div>
															{/if}

															<!-- Evidence Quote -->
															{#if rel.source_evidence}
																<div class="bg-white rounded-lg p-2.5 border border-[#E7DFD5] text-[11px] text-[#57534E] font-serif italic">
																	<span class="not-italic text-[10px] font-bold uppercase tracking-wide text-[#78716C] block mb-0.5">Evidenza Testuale Estratta:</span>
																	"{rel.source_evidence}"
																</div>
															{/if}
														</div>
													{/each}
												</div>
											</div>
										{/each}
									</div>
								{/if}

								<!-- VISTA CRONOLOGIA & REGISTRO STORICO ANALISI (Se currentMode === 'history') -->
								{#if currentMode === 'history'}
									{@const dynamicPhases = (() => {
										const phases: Array<{ type: 'REGEX' | 'LLM' | 'MANUAL'; title: string; model?: string; relations: any[] }> = [];

										// 1. Check Regex / Heuristics (Only if found)
										const regexRels = group.relations.filter((r: any) => r.identification_method === 'REGEX_HEURISTIC' || r.identification_method === 'HEURISTIC_CANDIDATE' || (!r.identification_method && !r.is_llm));
										if (regexRels.length > 0) {
											phases.push({
												type: 'REGEX',
												title: '⚡ Scansione Pattern Regex & Regole Euristiche',
												relations: regexRels
											});
										}

										// 2. Check AI Engine runs (Grouped dynamically by model/run)
										const llmRels = group.relations.filter((r: any) => r.identification_method?.includes('OLLAMA') || r.llm_model || r.identification_label?.toLowerCase().includes('ollama'));
										if (llmRels.length > 0) {
											const modelsMap: Record<string, any[]> = {};
											for (const r of llmRels) {
												const mKey = r.llm_model || selectedModel;
												if (!modelsMap[mKey]) modelsMap[mKey] = [];
												modelsMap[mKey].push(r);
											}
											for (const [mName, mRels] of Object.entries(modelsMap)) {
												phases.push({
													type: 'LLM',
													title: `🤖 Analisi AI Engine (Modello: ${mName})`,
													model: mName,
													relations: mRels
												});
											}
										} else if (taskResult?.llm_analyzed_articles?.includes(group.sourceArticle)) {
											phases.push({
												type: 'LLM',
												title: `🤖 Analisi AI Engine (Modello: ${selectedModel}) - 0 Rinvii Trovati`,
												model: selectedModel,
												relations: []
											});
										}

										// 3. Check Manual Human Interventions (Only if user actually added something)
										const manualRels = group.relations.filter((r: any) => r.identification_method === 'USER_MANUAL');
										if (manualRels.length > 0) {
											phases.push({
												type: 'MANUAL',
												title: '✍️ Inserimento & Modifica Manuale da Operatore',
												relations: manualRels
											});
										}

										return phases;
									})()}

									<div class="p-4 bg-white rounded-2xl border border-purple-200 space-y-4 shadow-2xs animate-in fade-in">
										<!-- Header Registro -->
										<div class="flex items-center justify-between border-b border-purple-100 pb-3 flex-wrap gap-2">
											<h4 class="font-display font-bold text-xs text-purple-950 flex items-center gap-2">
												<History class="w-4 h-4 text-purple-700 shrink-0" />
												📜 Registro Storico Analisi & Esecuzioni Reali: {group.sourceArticle}
											</h4>
											<span class="text-[11px] font-mono text-purple-900 bg-purple-100 border border-purple-300 px-2.5 py-0.5 rounded-lg font-bold">
												{dynamicPhases.length} {dynamicPhases.length === 1 ? 'Fase Eseguita' : 'Fasi Eseguite'}
											</span>
										</div>

										<!-- Timeline Dinamica Fasi Effettive -->
										<div class="space-y-3">
											{#if dynamicPhases.length === 0}
												<div class="p-4 bg-stone-50 border border-stone-200 rounded-xl text-xs text-stone-600 italic text-center">
													Nessuna fase di analisi o intervento manuale registrata finora per questo articolo.
												</div>
											{:else}
												{#each dynamicPhases as phase, phaseIdx}
													<div class="p-3.5 rounded-xl text-xs space-y-2 border
														{phase.type === 'REGEX' ? 'bg-amber-50/80 border-amber-200 text-amber-950' :
														 phase.type === 'LLM' ? 'bg-purple-50/90 border-purple-300 text-purple-950' :
														 'bg-emerald-50/80 border-emerald-200 text-emerald-950'}"
													>
														<div class="flex items-center justify-between font-bold">
															<span class="flex items-center gap-2 font-sans">
																<span class="px-2 py-0.5 rounded text-[10px] font-mono font-bold
																	{phase.type === 'REGEX' ? 'bg-amber-200 text-amber-950' :
																	 phase.type === 'LLM' ? 'bg-purple-200 text-purple-950' :
																	 'bg-emerald-200 text-emerald-950'}"
																>
																	FASE {phaseIdx + 1}
																</span>
																{phase.title}
															</span>
															<span class="font-mono text-[11px] px-2 py-0.5 rounded-md border
																{phase.type === 'REGEX' ? 'bg-amber-100 text-amber-900 border-amber-300' :
																 phase.type === 'LLM' ? 'bg-purple-100 text-purple-950 border-purple-300' :
																 'bg-emerald-100 text-emerald-900 border-emerald-300'}"
															>
																{phase.relations.length} {phase.relations.length === 1 ? 'Risultato' : 'Risultati'}
															</span>
														</div>

														{#if phase.relations.length > 0}
															<div class="space-y-2 pt-1">
																{#each phase.relations as r}
																	{@const targetName = r.target?.provision?.article || r.target?.raw_text || r.target_article || 'Rinvio Generico'}
																	<div class="p-3 bg-white rounded-xl border text-[11px] space-y-1.5 shadow-2xs
																		{phase.type === 'REGEX' ? 'border-amber-200' : phase.type === 'LLM' ? 'border-purple-200' : 'border-emerald-200'}"
																	>
																		<div class="flex items-center justify-between font-bold flex-wrap gap-1">
																			<span>Target Estratto: <strong class="text-purple-950">{targetName}</strong></span>
																			{#if r.source_version_label}
																				<span class="px-1.5 py-0.5 font-bold bg-[#FAF6F0] text-stone-700 border border-[#E7DFD5] rounded text-[10px] font-mono" title="Versione storica dell'articolo analizzata">
																					📄 {r.source_version_label}
																				</span>
																			{/if}
																			<span class="font-mono text-[10px] px-2 py-0.5 rounded border
																				{phase.type === 'REGEX' ? 'bg-amber-100 text-amber-900 border-amber-300' :
																				 phase.type === 'LLM' ? 'bg-purple-100 text-purple-950 border-purple-300' :
																				 'bg-emerald-100 text-emerald-900 border-emerald-300'}"
																			>
																				{r.family || 'REFERENCE'}
																			</span>
																		</div>
																		{#if r.source_evidence}
																			<div class="text-[10px] font-serif italic text-stone-700 bg-[#FAF6F0] p-2 rounded-lg border border-[#E7DFD5]">
																				"{r.source_evidence}"
																			</div>
																		{/if}
																	</div>
																{/each}
															</div>
														{:else if phase.type === 'LLM'}
															<p class="text-[11px] text-purple-900 italic font-sans">L'AI Engine ha eseguito la scansione dell'articolo e non ha riscontrato rinvii normativi.</p>
														{/if}
													</div>
												{/each}
											{/if}
										</div>
									</div>
								{/if}
							</div>
						</div>
					</div>

				</div>
			{/each}
		</div>
	{/if}

<style>
	@keyframes loading-slide {
		0% {
			transform: translateX(-100%);
			width: 30%;
		}
		50% {
			width: 65%;
		}
		100% {
			transform: translateX(350%);
			width: 30%;
		}
	}
	:global(.animate-loading-slide) {
		animation: loading-slide 1.8s infinite ease-in-out;
	}
</style>

<!-- Modal for Manual Relation Addition -->
{#if showAddModal}
	<div class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-xs">
		<div class="bg-white rounded-2xl max-w-2xl w-full p-5 sm:p-6 border border-[#E7DFD5] shadow-2xl space-y-4 animate-in fade-in max-h-[90vh] flex flex-col justify-between">
			<!-- Header -->
			<div class="flex items-center justify-between border-b border-[#E7DFD5] pb-3 shrink-0">
				<h3 class="text-base font-bold text-[#7A2222] font-display flex items-center gap-2">
					<Plus class="w-5 h-5 text-emerald-700" /> Aggiungi Riferimento Normativo Manuale
				</h3>
				<button onclick={() => (showAddModal = false)} class="text-stone-400 hover:text-stone-700 font-bold p-1">✕</button>
			</div>

			<div class="space-y-4 text-xs overflow-y-auto pr-1">
				<!-- Row 1: Article Selection + Historical Version Selection -->
				<div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
					<div>
						<label class="font-bold text-[#1C1917] block mb-1">Articolo Sorgente:</label>
						<select
							bind:value={addSourceArticle}
							class="w-full p-2.5 bg-[#FAF6F0] rounded-xl border border-[#E7DFD5] font-mono font-bold focus:outline-none focus:border-[#7A2222]"
						>
							{#each (articles || []) as art}
								{@const artName = art.article || art.id || `Art. ${art.numero}`}
								<option value={artName}>{artName}</option>
							{/each}
						</select>
					</div>

					<div>
						<label class="font-bold text-[#1C1917] block mb-1">Versione Storica / Testo:</label>
						<select
							bind:value={addSelectedVersionId}
							class="w-full p-2.5 bg-white rounded-xl border border-[#E7DFD5] font-bold focus:outline-none focus:border-[#7A2222]"
						>
							<option value="">
								{currentArticleVersions.length > 0 ? '🔄 Ultima Versione Vigente (Default)' : 'Disposizione Standard'}
							</option>
							{#each currentArticleVersions as ver, idx}
								<option value={ver.id || ver.version_date || ver.date}>
									📅 {ver.version_date || ver.date || `Versione #${idx + 1}`} ({ver.status || 'Storica'})
								</option>
							{/each}
						</select>
					</div>
				</div>

				<!-- Reader Box with Text Selection -->
				<div class="space-y-1.5">
					<div class="flex items-center justify-between text-[11px] font-bold text-[#78716C]">
						<span>📄 Testo dell'Articolo ({addSourceArticle}):</span>
						<span class="text-emerald-800 font-semibold flex items-center gap-1">
							💡 Evidenzia col mouse per selezionare la citazione
						</span>
					</div>
					<div
						role="region"
						aria-label="Testo articolo per selezione rinvio"
						onmouseup={handleTextSelection}
						onkeyup={handleTextSelection}
						tabindex="0"
						class="p-3 bg-[#FAF6F0] rounded-xl border border-[#E7DFD5] text-xs font-serif text-[#1C1917] leading-relaxed max-h-44 overflow-y-auto select-text shadow-inner cursor-text"
					>
						{addArticleText}
					</div>
				</div>

				<!-- Row 2: Relation Family + Target -->
				<div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
					<div>
						<label class="font-bold text-[#1C1917] block mb-1">Famiglia Relazione:</label>
						<select
							bind:value={addFamily}
							class="w-full p-2.5 bg-white rounded-xl border border-[#E7DFD5] font-bold focus:outline-none focus:border-[#7A2222]"
						>
							<option value="REFERENCE">REFERENCE (Rinvio / Citazione)</option>
							<option value="AMENDMENT">AMENDMENT (Abrogazione / Modifica)</option>
							<option value="APPLICATION">APPLICATION (Applicazione)</option>
							<option value="PRECEDENCE">PRECEDENCE (Deroga / Eccezione)</option>
							<option value="CONDITION">CONDITION (Condizione)</option>
						</select>
					</div>

					<div>
						<label class="font-bold text-[#1C1917] block mb-1">Atto / Articolo Destinazione:</label>
						<input
							type="text"
							bind:value={addTargetText}
							placeholder="es. Art. 3 del R.D. 262/1942"
							class="w-full p-2.5 bg-white rounded-xl border border-[#E7DFD5] font-mono font-bold focus:outline-none focus:border-[#7A2222]"
						/>
					</div>
				</div>

				<!-- Row 3: Selected Text / Evidence -->
				<div>
					<div class="flex items-center justify-between mb-1">
						<label class="font-bold text-[#1C1917]">Citazione Testuale Estratta / Evidenza:</label>
						{#if addEvidence}
							<span class="text-[10px] bg-emerald-100 text-emerald-900 px-2 py-0.5 rounded-md font-bold">
								✓ Selezionato dal testo ({addEvidence.length} caratteri)
							</span>
						{/if}
					</div>
					<textarea
						bind:value={addEvidence}
						placeholder="Seleziona il testo col mouse nel riquadro sopra oppure scrivilo manualmente qui..."
						rows="2"
						class="w-full p-2.5 bg-white rounded-xl border border-[#E7DFD5] focus:outline-none focus:border-[#7A2222] font-serif"
					></textarea>
				</div>
			</div>

			<!-- Footer Actions -->
			<div class="flex items-center justify-end gap-2 pt-3 border-t border-[#E7DFD5] shrink-0">
				<Button variant="outline" size="sm" onclick={() => (showAddModal = false)}>Annulla</Button>
				<Button variant="primary" size="sm" class="bg-[#7A2222] hover:bg-[#631B1B] text-white font-bold" onclick={submitAddRelation} disabled={!addSourceArticle || !addTargetText}>
					Salva Riferimento Manuale
				</Button>
			</div>
		</div>
	</div>
{/if}

<!-- Custom Svelte Modal for Delete Confirmation -->
{#if confirmDeleteModal && confirmDeleteModal.show}
	<div class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-xs animate-in fade-in">
		<div class="bg-white rounded-2xl max-w-md w-full p-5 border border-stone-200 shadow-2xl space-y-4">
			<div class="flex items-center gap-2.5 text-rose-700 font-bold text-sm font-display border-b border-stone-200 pb-2">
				<AlertTriangle class="w-5 h-5 text-rose-600 shrink-0" />
				<span>Conferma Eliminazione Riferimento</span>
			</div>

			<p class="text-xs text-stone-700 leading-relaxed font-sans">
				Sei sicuro di voler eliminare il riferimento <strong>"{confirmDeleteModal.targetRaw}"</strong> dall'articolo <strong>{confirmDeleteModal.sourceArticle}</strong>?
			</p>

			<div class="p-3 rounded-xl bg-rose-50 border border-rose-200 text-[11px] text-rose-900 font-mono">
				L'operazione rimuoverà la relazione dal proposal del task.
			</div>

			<div class="flex items-center justify-end gap-2 pt-2 border-t border-stone-200">
				<Button variant="outline" size="sm" onclick={() => (confirmDeleteModal = null)}>
					Annulla
				</Button>
				<Button variant="primary" size="sm" class="bg-rose-700 hover:bg-rose-800 text-white font-bold" onclick={confirmDeleteRelation}>
					Elimina Riferimento
				</Button>
			</div>
		</div>
	</div>
{/if}

<!-- Edit Reference Modal -->
{#if showEditModal}
	<div class="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4 animate-in fade-in">
		<div class="bg-white border border-[#E7DFD5] rounded-3xl p-6 md:p-8 max-w-xl w-full shadow-2xl space-y-5 max-h-[90vh] flex flex-col">
			<!-- Header -->
			<div class="flex items-center justify-between border-b border-[#E7DFD5] pb-4 shrink-0">
				<div class="flex items-center gap-2 text-[#7A2222]">
					<Pencil class="w-5 h-5" />
					<h3 class="font-serif text-lg font-bold text-[#1C1917]">Modifica Riferimento Normativo</h3>
				</div>
				<button onclick={() => (showEditModal = false)} class="p-1.5 rounded-lg text-stone-400 hover:text-stone-700 cursor-pointer">
					<X class="w-5 h-5" />
				</button>
			</div>

			<div class="space-y-4 text-xs overflow-y-auto pr-1">
				<!-- Row 1: Source Article Info -->
				<div class="p-3 bg-[#FAF6F0] rounded-xl border border-[#E7DFD5] flex items-center justify-between">
					<span class="font-bold text-[#7A2222]">📌 Articolo Origine: {editSourceArticle}</span>
					<span class="text-[11px] font-mono text-[#78716C]">Modifica con Tracciabilità AI/Uomo</span>
				</div>

				<!-- Reader Box with Text Selection -->
				<div class="space-y-1.5">
					<div class="flex items-center justify-between text-[11px] font-bold text-[#78716C]">
						<span>📄 Testo dell'Articolo ({editSourceArticle}):</span>
						<span class="text-emerald-800 font-semibold flex items-center gap-1">
							💡 Evidenzia col mouse per selezionare la citazione
						</span>
					</div>
					<div
						role="region"
						aria-label="Testo articolo per selezione citazione modifica"
						onmouseup={handleEditTextSelection}
						onkeyup={handleEditTextSelection}
						tabindex="0"
						class="p-3 bg-[#FAF6F0] rounded-xl border border-[#E7DFD5] text-xs font-serif text-[#1C1917] leading-relaxed max-h-44 overflow-y-auto select-text shadow-inner cursor-text"
					>
						{editArticleText}
					</div>
				</div>

				<!-- Row 2: Relation Family + Target -->
				<div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
					<div>
						<label class="block font-bold text-[#1C1917] mb-1">Famiglia di Relazione:</label>
						<select bind:value={editFamily} class="w-full p-2.5 bg-white border border-[#E7DFD5] rounded-xl font-bold focus:outline-none focus:border-[#7A2222]">
							<option value="REFERENCE">REFERENCE (Rinvio / Citazione)</option>
							<option value="AMENDMENT">AMENDMENT (Abrogazione / Modifica)</option>
							<option value="APPLICATION">APPLICATION (Applicazione)</option>
							<option value="PRECEDENCE">PRECEDENCE (Deroga / Precedenza)</option>
							<option value="CONDITION">CONDITION (Condizione Fattuale)</option>
						</select>
					</div>

					<div>
						<label class="block font-bold text-[#1C1917] mb-1">Atto / Articolo Destinazione:</label>
						<input type="text" bind:value={editTargetText} placeholder="es. Art. 143-bis" class="w-full p-2.5 bg-white border border-[#E7DFD5] rounded-xl font-mono font-bold focus:outline-none focus:border-[#7A2222]" />
					</div>
				</div>

				<!-- Row 3: Selected Text / Evidence -->
				<div>
					<div class="flex items-center justify-between mb-1">
						<label class="block font-bold text-[#1C1917]">Citazione Testuale Estratta / Evidenza:</label>
						{#if editEvidence}
							<span class="text-[10px] bg-emerald-100 text-emerald-900 px-2 py-0.5 rounded-md font-bold">
								✓ Selezionato dal testo ({editEvidence.length} caratteri)
							</span>
						{/if}
					</div>
					<textarea bind:value={editEvidence} rows="2" placeholder="Seleziona il testo col mouse nel riquadro sopra oppure scrivilo manualmente qui..." class="w-full p-2.5 bg-white border border-[#E7DFD5] rounded-xl font-serif italic focus:outline-none focus:border-[#7A2222]"></textarea>
				</div>

				<!-- Row 4: Note field for audit log -->
				<div>
					<label class="block font-bold text-[#1C1917] mb-1">Motivazione Modifica (per lo Storico Audit Log):</label>
					<input type="text" bind:value={editNote} placeholder="Spiegazione o motivazione della modifica apportata..." class="w-full p-2.5 bg-white border border-[#E7DFD5] rounded-xl focus:outline-none focus:border-[#7A2222]" />
				</div>
			</div>

			<!-- Footer Actions -->
			<div class="flex items-center justify-end gap-3 pt-4 border-t border-[#E7DFD5] shrink-0">
				<Button variant="outline" size="sm" onclick={() => (showEditModal = false)}>Annulla</Button>
				<Button variant="primary" size="sm" class="bg-[#7A2222] hover:bg-[#631B1B] text-white font-bold" onclick={submitEditRelation} disabled={!editSourceArticle || !editTargetText}>
					Salva Modifica
				</Button>
			</div>
		</div>
	</div>
{/if}

<!-- History & Audit Log Modal -->
{#if showHistoryModal && historyRelation}
	<div class="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4 animate-in fade-in">
		<div class="bg-white border border-[#E7DFD5] rounded-3xl p-6 md:p-8 max-w-xl w-full shadow-2xl space-y-5 max-h-[85vh] overflow-y-auto">
			<div class="flex items-center justify-between border-b border-[#E7DFD5] pb-4">
				<div class="flex items-center gap-2 text-purple-900">
					<History class="w-5 h-5 text-purple-700" />
					<h3 class="font-serif text-lg font-bold text-[#1C1917]">Registro Storico & Audit Log Riferimento</h3>
				</div>
				<button onclick={() => (showHistoryModal = false)} class="p-1.5 rounded-lg text-stone-400 hover:text-stone-700 cursor-pointer">
					<X class="w-5 h-5" />
				</button>
			</div>

			<div class="p-3 bg-[#FAF6F0] rounded-xl border border-[#E7DFD5] text-xs space-y-1">
				<p><strong>Articolo Sorgente:</strong> {historyRelation.source_article}</p>
				<p><strong>Target Corrente:</strong> {historyRelation.target?.provision?.article || historyRelation.target?.raw_text || historyRelation.target_article}</p>
				<p><strong>Stato Corrente:</strong> <span class="font-bold text-purple-800">{historyRelation.identification_label || historyRelation.identification_method}</span></p>
			</div>

			<div class="space-y-4">
				<h4 class="text-xs font-bold text-[#78716C] uppercase tracking-wider">Cronologia Eventi & Tracciabilità AI / Uomo</h4>
				{#if historyRelation.history && historyRelation.history.length > 0}
					<div class="relative pl-6 space-y-6 before:absolute before:left-2.5 before:top-2 before:bottom-2 before:w-0.5 before:bg-[#E7DFD5]">
						{#each historyRelation.history as evt}
							<div class="relative group">
								<div class="absolute -left-6 top-0.5 w-5 h-5 rounded-full border-2 border-white flex items-center justify-center text-[10px] shadow-xs {evt.action === 'CREATED_BY_AI' ? 'bg-purple-600 text-white' : 'bg-emerald-600 text-white'}">
									{evt.action === 'CREATED_BY_AI' ? '🤖' : '✍️'}
								</div>
								<div class="bg-[#FAF6F0] border border-[#E7DFD5] rounded-2xl p-4 text-xs space-y-2">
									<div class="flex items-center justify-between gap-2 border-b border-[#E7DFD5] pb-2">
										<span class="font-bold text-[#1C1917]">
											{evt.action === 'CREATED_BY_AI' ? '🤖 Estrazione Automatica AI' : evt.action === 'MODIFIED_BY_HUMAN' ? '✍️ Modificato da Utente Umano' : '📌 Evento Registro'}
										</span>
										<span class="text-[10px] font-mono text-[#78716C]">
											{new Date(evt.timestamp).toLocaleString('it-IT')}
										</span>
									</div>
									<div class="text-[11px] text-[#57534E] space-y-1.5">
										<p><strong>Esecutore:</strong> {evt.actor?.name || evt.actor?.type} {evt.actor?.model ? `(${evt.actor.model})` : ''}</p>
										{#if evt.actor?.system_prompt || historyRelation.full_system_prompt}
											<div class="mt-1 bg-[#1C1917] p-3 rounded-xl border border-stone-800 font-mono text-[10px] text-emerald-400 space-y-1">
												<span class="font-sans font-bold text-amber-300 uppercase tracking-wider block">📜 System Prompt Completo Utilizzato dall'AI:</span>
												<div class="max-h-40 overflow-y-auto whitespace-pre-wrap leading-relaxed select-text">{evt.actor?.system_prompt || historyRelation.full_system_prompt}</div>
											</div>
										{/if}
										{#if evt.diff && Object.keys(evt.diff).length > 0}
											<div class="mt-2 bg-white p-2.5 rounded-xl border border-[#E7DFD5] space-y-1 font-mono text-[10px]">
												<span class="font-bold text-[#7A2222] block font-sans uppercase">Differenze Modifiche (Diff):</span>
												{#each Object.entries(evt.diff) as [field, val]}
													<p>• {field}: <span class="line-through text-rose-700">{(val as any).old}</span> ➔ <span class="font-bold text-emerald-700">{(val as any).new}</span></p>
												{/each}
											</div>
										{/if}
										{#if evt.snapshot}
											<p class="italic text-[10px] text-[#78716C]">Snapshot iniziale: {evt.snapshot.family} ➔ {evt.snapshot.target_text}</p>
										{/if}
										{#if evt.note}
											<p class="mt-1 italic text-purple-900 bg-purple-50 p-2 rounded-lg border border-purple-200">"{evt.note}"</p>
										{/if}
									</div>
								</div>
							</div>
						{/each}
					</div>
				{:else}
					<div class="p-4 bg-[#FAF6F0] rounded-xl text-xs text-[#78716C] italic text-center">
						Nessuno storico pregresso registrato per questo riferimento.
					</div>
				{/if}
			</div>

			<div class="flex items-center justify-end pt-3 border-t border-[#E7DFD5]">
				<Button variant="primary" size="sm" class="bg-[#7A2222] hover:bg-[#631B1B] text-white font-bold" onclick={() => (showHistoryModal = false)}>Chiudi Audit Log</Button>
			</div>
		</div>
	</div>
{/if}
