# AgroValle – instrucciones para Claude

## Palabra inicial del mensaje

La primera palabra del mensaje del usuario decide quién hace el trabajo:

| Empieza con | Qué hacer |
|---|---|
| `consulta` | Pasar el resto del mensaje al agente **consultor** (Haiku, solo lee) y entregar su respuesta. No modificar archivos. |
| `programar` | Pasar el resto del mensaje al agente **programador** (Sonnet) para que escriba o cambie el código. Después revisar lo que hizo y contar qué cambió y qué pruebas corrió. |
| Otra palabra | Responder normalmente, sin agentes. |

No importan las mayúsculas ni los acentos (`Consulta`, `CONSULTA`, `Programar` valen igual). Los agentes están definidos en `.claude/agents/consultor.md` y `.claude/agents/programador.md`.
