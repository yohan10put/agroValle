# Cómo colaborar en agroValle

Repositorio: https://github.com/yohan10put/agroValle

## 1. Una sola vez: preparar tu computadora

1. Crea una cuenta en https://github.com (si aún no tienes) **con el mismo correo al que te llegó la invitación**.
2. Acepta la invitación: revisa tu correo ("yohan10put invited you to collaborate") o entra a
   https://github.com/yohan10put/agroValle/invitations y pulsa **Accept invitation**.
   Sin aceptarla puedes descargar el proyecto, pero **no podrás subir cambios**.
3. Instala Git: https://git-scm.com/download/win (deja las opciones por defecto).
4. Abre PowerShell y configura tu nombre y correo (los de tu cuenta de GitHub):

   ```powershell
   git config --global user.name "Tu Nombre"
   git config --global user.email "tu-correo@gmail.com"
   ```

   Revisa que quedó bien con `git config user.name`: si no sale tu nombre, tus commits
   aparecen como "unknown" y no se sabe quién hizo cada cambio.

5. Descarga el proyecto:

   ```powershell
   cd $HOME\Documents
   git clone https://github.com/yohan10put/agroValle.git
   cd agroValle
   ```

6. Prepara el entorno para ejecutarlo (ver `README.md`):

   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   pip install -r requirements-dev.txt
   copy .env.example .env
   ```

   El archivo `.env` es solo tuyo: **nunca lo subas** (ya está en `.gitignore`).

## 2. Cada vez que vayas a trabajar

```powershell
git checkout main
git pull
git checkout -b mi-cambio
```

Usa un nombre de rama que diga lo que haces, por ejemplo `formulario-productor`.

## 3. Guardar y subir tus cambios

```powershell
git add .
git commit -m "Describe brevemente lo que cambiaste"
git push -u origin mi-cambio
```

La primera vez que hagas `push`, Windows abrirá una ventana para iniciar sesión en GitHub.

## 4. Antes de pedir el Pull Request (Definición de Terminado)

Un cambio está **terminado** cuando cumple todo esto:

1. Hace lo que pide la historia de usuario y sus criterios de aceptación.
2. Tiene pruebas automáticas para lo nuevo o lo que se corrigió.
3. Pasa la revisión de estilo PEP 8 (sin avisos):

   ```powershell
   python -m flake8
   ```

4. Pasan todas las pruebas y no faltan migraciones:

   ```powershell
   python manage.py makemigrations --check --dry-run
   python manage.py test
   ```

5. En GitHub, la revisión automática **Calidad** del Pull Request sale en verde
   (repite los pasos 3 y 4, revisa la configuración de producción y exige al menos 85 % de cobertura).
6. Otro integrante del equipo revisó el código y lo aprobó.

## 5. Unir tus cambios al proyecto (Pull Request)

1. Entra a https://github.com/yohan10put/agroValle — aparecerá un botón **Compare & pull request**.
2. Escribe qué cambiaste y pulsa **Create pull request**.
3. Otro compañero lo revisa y pulsa **Merge pull request**.
4. Después, todos actualizan su copia:

   ```powershell
   git checkout main
   git pull
   ```

## Reglas del equipo

- No trabajen directamente en `main`: siempre en una rama y con Pull Request.
- No unan un Pull Request si la revisión **Calidad** está en rojo.
- Hagan `git pull` en `main` antes de empezar algo nuevo, para evitar conflictos.
- Si dos personas cambian la misma parte de un archivo, Git avisará de un *conflicto*:
  abran el archivo, dejen la versión correcta, borren las marcas `<<<<<<<`, `=======`, `>>>>>>>`
  y hagan `git add` + `git commit`.
- Nunca suban contraseñas, el archivo `.env` ni la base de datos.
