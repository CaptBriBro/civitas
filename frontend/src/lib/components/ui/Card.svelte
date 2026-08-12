<script lang="ts">
	interface Props {
		title?: string;
		subtitle?: string;
		children?: any;
	}

	let { title = '', subtitle = '', children }: Props = $props();
</script>

<div class="bg-white rounded-2xl p-5 sm:p-6 border border-[#E7DFD5] shadow-xs">
	{#if title}
		<div class="mb-4">
			<h3 class="text-base font-semibold text-[#1C1917] flex items-center gap-2 font-display">
				{title}
			</h3>
			{#if subtitle}
				<p class="text-xs text-[#78716C] mt-0.5">{subtitle}</p>
			{/if}
		</div>
	{/if}
	{@render children?.()}
</div>
