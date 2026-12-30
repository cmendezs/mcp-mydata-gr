import { defineConfig } from "astro/config";
import starlight from "@astrojs/starlight";
import starlightLlmsTxt from "starlight-llms-txt";

export default defineConfig({
  site: "https://cmendezs.github.io",
  base: "/mcp-mydata-gr/",
  integrations: [
    starlight({
      title: "mcp-mydata-gr",
      description: "MCP server for Greek e-invoicing on AADE myDATA v2.0.2: build for your licensed provider, or call AADE directly",
      customCss: ["./src/styles/docs-theme.css"],
      social: [
        { icon: "github", label: "GitHub", href: "https://github.com/cmendezs/mcp-mydata-gr" },
      ],
      locales: {
        root: { label: "English", lang: "en" },
        el: { label: "Ελληνικά", lang: "el" },
      },
      sidebar: [
        { label: "Overview", link: "/" },
        { label: "Tools", link: "/tools/" },
        { label: "Changelog", link: "/changelog/" },
        { label: "Contributing", link: "/contributing/" },
        { label: "Security", link: "/security/" },
        { label: "Code of Conduct", link: "/code-of-conduct/" },
      ],
      plugins: [
        starlightLlmsTxt({
          projectName: "mcp-mydata-gr",
          description: "MCP server for Greek e-invoicing on AADE myDATA v2.0.2: build for your licensed provider, or call AADE directly",
          customSets: [
            {
              label: "Key links",
              description: "PyPI and MCP registry entries",
              links: ["https://pypi.org/project/mcp-mydata-gr/", "https://registry.modelcontextprotocol.io/v0/servers?search=io.github.cmendezs/mcp-mydata-gr"],
            },
          ],
        }),
      ],
    }),
  ],
});
