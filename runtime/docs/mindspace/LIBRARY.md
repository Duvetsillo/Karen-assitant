# Biblioteca v4 — checkpoint local

## Recorrido y fuentes

Séptima sala al este del pasillo, sin cambiar coordenadas, muebles, spawn o velocidad
de las seis salas originales. El mapa original sigue en su capa 768×512; el lienzo
extendido mide 1104×512. Biblioteca, estanterías y mesa se dibujan aparte. Personajes,
caminata, luces y presencia conservan sus capas. Entrada lateral bidireccional;
el catálogo se abre con E o el botón de interacción cerca del terminal. No exige
conexión para entrar/salir. Servidores/Reuniones conservan sus condiciones originales.

Catálogo autenticado: Archivo Mindspace y Obsidian, búsqueda literal sin LLM,
páginas de 20, vista previa solo bajo demanda y texto seguro. No se devuelve SQL,
bases, credenciales, auditoría ni el vault completo. El Archivo no tiene un productor
existente de proyectos/decisiones/propuestas estructurados: aparece No conectada.
La representación de registros con fecha/autor/procedencia se comprueba únicamente
mediante un proveedor de QA claramente separado; no son recuerdos reales.

Obsidian reutiliza la configuración y el índice existentes: apertura SQLite mode=ro,
query_only, coincidencia exacta del ámbito original, filtros antes de paginar y
rechazo de traversal, symlinks, junctions, enlaces duros y nombres sensibles usando
los validadores existentes. No se crea/reindexa ninguna carpeta. La previa indexada
está limitada a 4000 caracteres; no ejecuta instrucciones de notas. Un cambio de
permisos/configuración que no coincida con el índice bloquea la fuente.

## Ejecución local independiente

Desde runtime, con los recursos YA existentes de este PC:

```powershell
$env:KAREN_OBSIDIAN_CONFIG='C:\karen\.private\obsidian.json'
$env:MINDSPACE_OBSIDIAN_INDEX='C:\karen\.private\obsidian-index.sqlite3'
python -m mindspace.preview --port 8786 --data .private/mindspace-library-review
```

Abrir http://127.0.0.1:8786/v4. Clave local en
runtime/.private/mindspace-library-review/operator.key. Sin esas dos variables,
Obsidian aparece No conectada. No modificar ámbitos para intentar conectarla.
La vista anterior sigue en /; los previews 8784 y servidor 8780 no se sustituyen.
No se ha desplegado este incremento, ni se ha conectado con CT101.

## Evidencia final

Doce contratos Node de geometría, presencia y animaciones correctos. Suite combinada
de 46 pruebas Python: 44 correctas y dos omitidas en Windows. Quince grupos reales
Chromium/Playwright correctos: entrada/salida por teclado y touch CDP, interacción
E/botón, fecha/autor/procedencia de archivo sintético, búsqueda, paginación,
vista previa y ruta no autorizada bloqueada. Cero errores JavaScript y cero
solicitudes de inferencia. Las trece regresiones anteriores siguen correctas.
Índice real autorizado del PC: primera página de veinte y una vista previa acotada
verificadas sin imprimir notas. HTTP autenticado real en 8786: Obsidian conectado,
Archivo no conectado, sin credencial 401 y ruta fuera de ámbito 403. SHA-256 tanto
del índice real como del temporal permaneció igual tras las consultas. El navegador
usa datos aislados para ambas secciones; el Archivo real no se ha simulado.
Revisión visual de la captura local: seis salas conservadas, extensión clara,
personajes separados. Letreros bitmap evitan cambios por carga de fuentes.

Para continuar: incorporar un productor real y autorizado de proyectos/decisiones/
propuestas solo si ya existe un contrato de lectura; no inferirlo del historial o
la auditoría. iPhone físico pendiente. No se desplegó ni se hizo push.

Verificación reproducible desde runtime:

```text
python -m unittest qa.test_mindspace_library qa.test_mindspace_v4 qa.test_mindspace qa.test_mindspace_residents
node --test qa/test_mindspace_v4.mjs
node qa/verify_mindspace_v4.cjs
```

La prueba de navegador crea y cierra su propio servidor efímero; no usa 8780/CT101.
Artefactos privados: .private/mindspace-v4-qa/results.json, desktop.png,
library-desktop.png y mobile.png en la raíz del repositorio.

Reversión: revertir únicamente el commit de Biblioteca, conservando el trabajo
ajeno que continúa sin confirmar. El preview 8786 puede detenerse sin afectar Pet,
8784 ni el servidor. No restaurar ni borrar el índice/vault: no fueron modificados.
No confundir este commit con d4c0548, que documenta la recuperación del Pet.
