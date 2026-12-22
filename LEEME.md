# Mis llamados: instalación

1. Creá una cuenta en github.com y un repositorio **público** (para usar Pages gratis).
2. Subí `buscador.py`, `perfil.json` y este archivo. Para el automatismo: Add file > Create new file,
   nombre `.github/workflows/buscar.yml`, y pegá el contenido.
3. Gmail: activá la verificación en dos pasos y creá una "contraseña de aplicación"
   en https://myaccount.google.com/apppasswords
4. En el repositorio: Settings > Secrets and variables > Actions. Creá `CORREO` (tu Gmail)
   y `CORREO_CLAVE` (la contraseña de aplicación, no la de tu cuenta).
5. Actions > Buscar llamados > Run workflow.
6. Settings > Pages > Deploy from a branch > `main`, carpeta `/docs`. Ahí queda tu web.

La página y `perfil.json` son públicos: no pongas datos personales ni subas tu CV.
Revisá siempre las bases: el filtro busca palabras, no confirma que cumplas los requisitos.
