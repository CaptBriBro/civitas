import { sveltekit } from '@sveltejs/kit/vite';
import tailwindcss from '@tailwindcss/vite';
import { defineConfig } from 'vite';

export default defineConfig({
	plugins: [tailwindcss(), sveltekit()],
	server: {
		port: 5169,
		strictPort: false,
		host: true,
		proxy: {
			'/api': {
				target: 'http://localhost:8069',
				changeOrigin: true,
				secure: false
			}
		}
	}
});
