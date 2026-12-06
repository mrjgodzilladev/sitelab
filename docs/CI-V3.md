# Recuperação da CI

Nos runs [47399397504](https://github.com/mrjgodzilladev/sitelab/actions/runs/47399397504) e [47399533542](https://github.com/mrjgodzilladev/sitelab/actions/runs/47399533542), o GitHub CLI confirmou Ubuntu 26.04.1 no job Node 24.22.3. O backend e o frontend chegaram a 64 Pytest e 3 Vitest aprovados. O Playwright chegou à inicialização do navegador. O Chromium headless shell encerrou com `No usable sandbox!` e SIGTRAP. Isso localiza a falha no ambiente do sandbox, antes das asserções de interface. O log menciona restrições AppArmor de namespaces como causa possível. A configuração efetiva do kernel hospedado ficou sem inspeção.

O backend agora tem um job independente. A matriz de frontend mantém Node 24 e 26 e desativa o cancelamento em cascata. A configuração fixa Ubuntu 22.04 no frontend, com Chromium do Playwright e `chromiumSandbox: true`. O passo de instalação de dependências do navegador continua no runner hospedado. O teste de capturas roda explicitamente com dados fictícios. Falhas de E2E podem guardar capturas, contexto e versões do ambiente por sete dias. O servidor FastAPI de E2E usa SQLite temporário, fixtures locais e loopback, com stderr visível em caso de falha.

Os três SHAs herdados constam do [parecer V2](release-readiness.md). O SHA do [Upload Artifact v4.6.2](https://github.com/actions/upload-artifact/releases/tag/v4.6.2) foi conferido por `git ls-remote`. As permissões são `contents: read`, com checkout sem persistência das credenciais.

Localmente os Node 24.22.3 e 26.13.1 passaram em instalação, TypeScript, Vitest, build e os seis E2E com Chromium CachyOS e sandbox habilitado. Falta validar no runner escolhido, com o browser empacotado pelo Playwright e as duas versões de Node. A confirmação depende de push posterior pelo mantenedor.

[CI do Playwright](https://playwright.dev/docs/ci) · [Plataformas suportadas](https://playwright.dev/docs/intro#system-requirements) · [Política AppArmor de namespaces no Chromium](https://chromium.googlesource.com/chromium/src/+/main/docs/security/apparmor-userns-restrictions.md)
