<script lang="ts">
	import { page } from '$app/state';
	import { Home, CheckSquare, Cpu, MessageSquare, FileText, Settings, PlusCircle, Scale, Send, Sparkles } from 'lucide-svelte';

	let currentPath = $derived(page.url.pathname);

	function isActive(path: string) {
		if (path === '/') return currentPath === '/';
		return currentPath === path || currentPath.startsWith(path + '/');
	}
</script>

<aside class="w-64 bg-[#FAF6F0] border-r border-[#E7DFD5] p-4 flex flex-col justify-between shrink-0 min-h-[calc(100vh-65px)]">
	<div class="space-y-6">
		<!-- Main Navigation Links -->
		<nav class="space-y-1">
			<a
				href="/"
				class="flex items-center gap-3 px-3 py-2 text-xs font-semibold rounded-xl transition-all {isActive('/') ? 'bg-[#7A2222] text-white shadow-xs' : 'text-[#57534E] hover:bg-white/80 hover:text-[#1C1917]'}"
			>
				<Home class="w-4 h-4" /> Dashboard
			</a>

			<a
				href="/activities"
				class="flex items-center gap-3 px-3 py-2 text-xs font-semibold rounded-xl transition-all {isActive('/activities') ? 'bg-[#7A2222] text-white shadow-xs' : 'text-[#57534E] hover:bg-white/80 hover:text-[#1C1917]'}"
			>
				<CheckSquare class="w-4 h-4" /> Attività Civitas
			</a>

			<a
				href="/ollama"
				class="flex items-center gap-3 px-3 py-2 text-xs font-semibold rounded-xl transition-all {isActive('/ollama') ? 'bg-[#7A2222] text-white shadow-xs' : 'text-[#57534E] hover:bg-white/80 hover:text-[#1C1917]'}"
			>
				<Cpu class="w-4 h-4" /> Ollama & Benchmark
			</a>

			<a
				href="/playground"
				class="flex items-center gap-3 px-3 py-2 text-xs font-semibold rounded-xl transition-all {isActive('/playground') ? 'bg-[#7A2222] text-white shadow-xs' : 'text-[#57534E] hover:bg-white/80 hover:text-[#1C1917]'}"
			>
				<MessageSquare class="w-4 h-4" /> Playground & Prompt
			</a>

			<a
				href="/proposals"
				class="flex items-center gap-3 px-3 py-2 text-xs font-semibold rounded-xl transition-all {isActive('/proposals') ? 'bg-[#7A2222] text-white shadow-xs' : 'text-[#57534E] hover:bg-white/80 hover:text-[#1C1917]'}"
			>
				<FileText class="w-4 h-4" /> Bozzario & Sottomissioni
			</a>

			<a
				href="/settings"
				class="flex items-center gap-3 px-3 py-2 text-xs font-semibold rounded-xl transition-all {isActive('/settings') ? 'bg-[#7A2222] text-white shadow-xs' : 'text-[#57534E] hover:bg-white/80 hover:text-[#1C1917]'}"
			>
				<Settings class="w-4 h-4" /> Impostazioni Client
			</a>
		</nav>

		<!-- Categories & Legal Objects Links -->
		<div class="pt-4 border-t border-[#E7DFD5] space-y-1">
			<span class="px-3 text-[10px] font-bold tracking-wider text-[#A8A29E] uppercase block mb-2">Categorie Knowledge Base</span>

			<a
				href="/activities"
				class="flex items-center gap-2.5 px-3 py-1.5 text-xs rounded-lg transition-colors text-[#57534E] hover:bg-white/80 hover:text-[#1C1917]"
			>
				<Scale class="w-3.5 h-3.5 text-[#7A2222]" /> Codici ed Atti Normativi
			</a>

			<a
				href="/proposals?filter=submitted"
				class="flex items-center gap-2.5 px-3 py-1.5 text-xs rounded-lg transition-colors text-[#57534E] hover:bg-white/80 hover:text-[#1C1917]"
			>
				<Send class="w-3.5 h-3.5 text-[#7A2222]" /> Sottomissioni Civitas
			</a>

			<a
				href="/playground"
				class="flex items-center gap-2.5 px-3 py-1.5 text-xs rounded-lg transition-colors text-[#57534E] hover:bg-white/80 hover:text-[#1C1917]"
			>
				<Sparkles class="w-3.5 h-3.5 text-[#7A2222]" /> Extractor & Fattispecie
			</a>
		</div>
	</div>

	<!-- Contribute Banner Card -->
	<div class="mt-8 bg-white border border-[#E7DFD5] rounded-2xl p-4 shadow-xs text-center space-y-2">
		<h4 class="text-xs font-bold text-[#1C1917]">Bozzario Giuridico Locale</h4>
		<p class="text-[11px] text-[#78716C]">Lavora alle proposte in locale ed in modalita' Guest.</p>
		<a href="/proposals" class="inline-flex items-center justify-center gap-1.5 w-full py-2 px-3 text-xs font-semibold bg-[#7A2222] text-white rounded-xl hover:bg-[#631B1B] shadow-xs transition-colors">
			<PlusCircle class="w-3.5 h-3.5" /> Nuova Bozza
		</a>
	</div>
</aside>
