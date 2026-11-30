# Contexto del proyecto @elotrolado.ia (léelo entero antes de hacer nada)

Última actualización: 30-nov-2026. Escrito por Claude para continuar el trabajo en un chat nuevo.

## Qué quiere el dueño de la cuenta
- Que Claude gestione el Instagram **@elotrolado.ia** (cuenta profesional, id Instagram `17841457928792014`).
- **4 vídeos al día**, publicados automáticamente, con al menos 2–3 horas entre uno y otro. Claude elige los horarios.
- **Formato:** solo los vídeos **interactivos de "Opción A / Opción B"** (historias de terror/misterio por capítulos donde el público decide).
- **Las animaciones las hace Claude**, programándolas (Python + PIL + ffmpeg), con **exactamente el mismo estilo** que el vídeo de referencia (`referencia/ultimo_refugio_parte3.mp4`). NO usar ElevenLabs para generar vídeo.
- **Voz (elegida por el dueño el 30-nov):** voice_id **`eEyWolF7iBpMA65GbtAm`** (https://elevenlabs.io/voices/eEyWolF7iBpMA65GbtAm), modelo `eleven_v4`. Ya NO usar `wfwG5A1z7UhZfYQ68gAv`.
- **Miniatura obligatoria en cada vídeo:** portada con el nombre de la historia + **"PARTE N"** (para que el perfil quede ordenado y la gente encuentre la parte donde se quedó). Se genera con el motor y se sube como `cover_url` al publicar.
- **Votación:** tras publicar cada vídeo, Claude publica **dos comentarios**: "Opción A" y "Opción B". La gente vota dándoles "me gusta" (o comentando A/B). El siguiente capítulo sigue la opción ganadora.
- **Si nadie vota:** Claude elige la opción que más enganche y sigue, **sin pedir permiso**. El texto puede decir "Habéis escogido la B" (como hacía la cuenta), pero sin inventar cifras de votos.
- **Cada día, antes de los vídeos nuevos:** analizar las estadísticas del día anterior (gancho/saltos en 3 s, tiempo medio visto, comentarios, compartidos, guardados, votos) y mejorar.
- **Prioridad:** historias con mucho gancho e intriga; cada vídeo mejor que el anterior.
- **Antes de publicar en automático:** mandar al dueño **2 muestras completas** (animación + voz + texto) para que las apruebe.
- El dueño escribe en español y quiere las respuestas **todo en español**, explicadas paso a paso y sencillas (usa el móvil).

## Herramientas conectadas y cómo se usan
- **Windsor.ai for Social Media** → leer estadísticas/comentarios (`get_data`, conector `instagram`) y publicar (`execute_action`, acción `create_video_post`, campo `video_url`). Comentarios de votación: acción `create_comment` con `media_id`.
  - Prueba gratuita: solo deja leer los **últimos 30 días**.
  - **No puede borrar** publicaciones (falta permiso `instagram_manage_contents`; habría que reconectar Instagram en Windsor "con Facebook").
  - Instagram exige que el vídeo esté en una **URL pública directa**.
- **GitHub** → repositorio público `laryhoverone-max/elotrolado.ia` con **GitHub Pages activado** (rama main). Claude puede hacer push.
  - Los vídeos se suben a `videos/` y se publican desde `https://laryhoverone-max.github.io/elotrolado.ia/videos/NOMBRE.mp4`.
  - **Probado el 30-nov: funciona** (se publicó un Reel de prueba desde esa URL; el dueño lo borrará a mano).
- **ElevenLabs** → solo para la **voz** (`creative_generate_speech`). Cuenta **gratuita: 10.000 créditos/mes**; una frase de ~140 caracteres gastó 149 créditos (un vídeo de 40 s ≈ 600–800). Con 4 vídeos/día los créditos no llegan: habrá que avisar al dueño de que necesita un plan de pago.
  - Para descargar el MP3 (`full_res_url` vía `creative_get_generations`) el espacio de trabajo necesita acceso de red a **`elevenlabsusercontent.com`**. En el chat anterior estaba bloqueado (error 403 del proxy). El dueño iba a activarlo en ajustes; **comprobarlo lo primero**.
- Red del espacio de trabajo: GitHub y pypi funcionan; Instagram CDN, ElevenLabs, Dropbox y Cloudinary estaban bloqueados.

## Estilo de animación (sacado del vídeo de referencia)
- Vertical 720×1280, 30 fps, animación **2D plana** de estilo vectorial, fondo azul marino muy oscuro con degradado, estrellitas/partículas y viñeta.
- **Protagonista "EL HOMBRE"**: primer plano de frente, pelo morado oscuro, auriculares grandes oscuros, ojos verde azulado, rubor, jersey azul marino con franja naranja. También plano de espaldas bajo un cono de luz cálido, con escalera y trampilla.
- **Pantallas de cámara/interfono**: marco redondeado, pantalla verde tipo visión nocturna con líneas de barrido, etiqueta arriba ("CAM 03 · SUELO DEL DORMITORIO", "INTERFONO · TRAMPILLA"), "REC ●" rojo parpadeando y sello abajo ("DÍA 47 · 03:12:05"). Personajes dentro en verde y sombras negras con ojos blancos.
- **Etiquetas en cápsula** arriba: "DÍA 47" (verde), "HABÉIS ESCOGIDO · B" (naranja), "EL HOMBRE" (azul), "SOLO CABE UNO" / "LA TRAMPILLA CEDE" (rojo).
- **Subtítulos** grandes en Inter Bold, centrados en el tercio inferior, que se revelan palabra a palabra (las que faltan en gris). Diálogos entre «comillas».
- Momentos de tensión: tinte rojo en el fondo y en el borde de la pantalla.
- **Final**: pantalla partida "¿QUÉ HACES?" con **A** (círculo naranja) y **B** (círculo azul) y la descripción de cada opción → luego "CONTINUARÁ · PARTE N · TÚ ELIGES" con dos botones (A naranja, B azul) y "La parte N la decides tú".
- El primer intento de réplica está en `motor/render_muestra.py` (escenas: espalda + cono de luz, cara de frente, interfono con silueta, cara verde en el monitor). Fotogramas de referencia en `referencia/`.

## Análisis de la cuenta (datos al 28-nov-2026)
- 65 seguidores, 13 Reels en 30 días. Bio: "Novelas creadas con IA". Antes mezclaba frutinovelas (vídeo 3D con IA), terror e interactivos.
- Serie interactiva:
  | Vídeo | Fecha (UTC) | Vistas | Media vista | Saltos 3 s |
  |---|---|---|---|---|
  | El último refugio P1 ("Qué haces en esta situación") | 24-nov 01:08 | 1.230 | 16 s | 50 % |
  | El último refugio P2 ("Escogieron la opción B") | 25-nov 13:16 | 1.294 | 30 s | 31 % (mejor) |
  | El último refugio P3 | 26-nov 12:27 | 315 | 19 s | 36 % |
  | Piso 13 | 26-nov 20:26 | 1.280 | 34 s | 46 % |
  | Habitación 6 | 27-nov 21:51 | 859 | 18 s | 47 % |
  | Salida 0 | 27-nov 21:42 | 550 | 14 s | 39 % |
- Conclusiones: vídeos demasiado largos (80–88 s y la gente ve 15–34 s → hacerlos de 35–45 s); el inicio es lento (gancho fuerte en el primer segundo); solo P2 tuvo los comentarios A/B y fue el que más votos recibió; no publicar dos vídeos con minutos de diferencia; poner siempre los comentarios de votación.
- Votos pendientes: **El último refugio → B** (para la P4; nadie votó la P3, Claude eligió B). **Piso 13 → A** (1 voto razonado). Habitación 6 y Salida 0 → sin votos (elige Claude).
- Menos de 100 seguidores → Instagram no da países. El público parece latinoamericano.

## Horarios decididos (hora de Canarias, UTC+0 en invierno)
**15:00, 18:00, 21:00 y 00:00.**

## Trama de las series
- **El último refugio:** un hombre lleva semanas en un búnker bajo tierra, con cascos y una radio. Por las cámaras ve sombras. Alguien llama a la trampilla imitando voces ("Papá… ábreme. Tengo frío"). La voz de la radio era la suya; 47 emisiones con un solo oyente: él. Final de P3: A = abrir la trampilla y salir / B = preguntarle quién es. **P4 (opción B):** pregunta "¿Quién eres?" y la voz responde "Soy tú. Dentro de tres días."; tiene que saber cosas que solo él sabe.
- **Piso 13:** alguien entra en un piso que no existe y ve personas exactamente iguales a él. **P2 (opción A):** entra en el piso y todos los vecinos tienen su cara.

## Motor de vídeo (hecho el 30-nov)
- `motor/motor.py guiones/X.json voz.mp3 salida.mp4` → MP4 720×1280 30 fps con voz + música ambiente sintetizada (dron, golpe grave en cada corte, latido en escenas con `"tension": true`), volumen normalizado. Tarda ~1 min.
- Opción `--muestras 1.0,5.5` → solo PNG de esos segundos, para revisar el aspecto.
- Guion JSON: ver `guiones/refugio_p4.json` y `guiones/piso13_p2.json`. Tipos de escena: `espalda`, `cara` (animo preocupado|susto, habla), `monitor` (contenido silueta|cara_verde|caras|vacio, etiqueta, sello, texto_pantalla), `registro` (filas), `pasillo` (avance), `eleccion` (pregunta, A/B con titulo, detalle, icono trampilla|radio|puerta|silla|pregunta), `continuara` (siguiente, boton_A, boton_B). Todas aceptan `pills` y `tension`.
- **Voz:** se genera UN solo audio por vídeo uniendo las `voz` de todas las escenas con `" [pause] "` (función `texto_voz()`), con `eleven_v4`, voz `eEyWolF7iBpMA65GbtAm`, `generations_count: 1`. Cuesta ≈ 1 crédito por carácter (≈ 565 por vídeo de 35 s). Los cortes de escena se calculan solos a partir de los silencios del audio.
- La escena `eleccion` añade 1,5 s de pausa para leer las opciones.
- **Miniatura:** `python3 motor/motor.py --miniatura guiones/X.json videos/X.jpg` → JPEG 1080×1920 con título de la serie, "PARTE N" y "TÚ ELIGES A/B"; el texto cae dentro del recorte 3:4 de la cuadrícula. Opcional en el guion: `"miniatura": {"escena": 0}` (qué escena se usa de fondo).
- **Publicar:** subir `videos/X.mp4` y `videos/X.jpg` al repositorio (push a main), esperar ~1 min a GitHub Pages y llamar a `create_video_post` con `video_url` y **`cover_url`** = `https://laryhoverone-max.github.io/elotrolado.ia/videos/X.jpg`.
- La descarga de `elevenlabsusercontent.com` **ya funciona** (activado el 30-nov).

## Reglas de variedad (pedidas por el dueño el 30-nov) — OBLIGATORIAS
- **Cada historia nueva tiene que ser distinta**: otra ambientación, otra paleta de colores y otro protagonista. Nunca dos series seguidas con el mismo aspecto.
- En el guion: `"paleta"` (noche, ambar, carmesi, esmeralda, violeta, hielo, oxido), opcional `"pantalla"` (verde, ambar, cian, blanco, rojo) y `"protagonista"`: `piel` (clara|media|oscura|palida), `pelo` [r,g,b], `peinado` (rizos|corto|flequillo|largo), `jersey`, `franja`, `ojos`, `cascos` true/false. Usar en las series nuevas paletas que no estén ya en `estado/series.json` (violeta y oxido están libres).
- Tramas con **gancho en el primer segundo** (la frase más inquietante va primero), giro fuerte a mitad y final con dilema A/B de verdad (las dos opciones tentadoras).
- Cambiar los tipos de escena y el orden entre vídeos. Tipos disponibles: `espalda`, `cara`, `monitor`, `registro`, `pasillo` (numero), `movil` (modo llamada|chat), `casa` (ventana, encendidas, vacia, parpadeo), `eleccion`, `continuara`. **Si una historia pide un sitio nuevo (bosque, coche, autobús, sótano…), añade un tipo de escena nuevo a `motor/motor.py`**, compruébalo con `--muestras` y súbelo.
- Iconos de la elección: trampilla, radio, puerta, silla, ojo, telefono, bombilla, llave, pregunta.
- Cada guion lleva también `caption`, `comentario_A` y `comentario_B` (ver `guiones/llamada_p1.json`).

## Estado y cola (desde el 30-nov)
- `estado/cola.json`: vídeos ya hechos con su hora de publicación. `estado/series.json`: series, última parte, media_ids, trama y opciones del último final. `estado/registro.md`: registro de publicaciones y análisis diario.
- Publicaciones automáticas: una tarea programada a las 14:50, 17:50, 20:50 y 23:50 (Canarias) que publica a las 15:00, 18:00, 21:00 y 00:00.

## Plan pendiente (en este orden)
1. ~~Comprobar ElevenLabs~~ ✅ hecho.
2. ~~Motor reutilizable~~ ✅ hecho (`motor/motor.py`).
3. ✅ Muestras hechas y enviadas. El dueño pidió (30-nov 01:21) cambiar la voz y añadir miniaturas con "Parte N" → rehechas con la voz nueva (38 s y 37 s) + miniaturas, reenviadas ~01:40. **Esperando aprobación.** Aún no se han publicado. Guiones en `guiones/`.
4. ✅ Aprobado el 30-nov 01:28. El dueño pidió 4 historias NUEVAS para el 30-nov (hechas: llamada_p1, vecino_p1, turno_p1, somosdos_p1, en la cola) y que se publiquen a sus horas. Tarea programada creada. Detalle original: crear **4 tareas programadas diarias** (15:00, 18:00, 21:00, 00:00 Canarias). Cada una: clonar este repositorio, leer este archivo y `estado/`, analizar estadísticas y votos, escribir el siguiente episodio, generar la voz, renderizar el vídeo y la miniatura, subir ambos a `videos/`, publicar con `create_video_post` (con `cover_url`), publicar los comentarios "Opción A" y "Opción B" y actualizar el estado en el repositorio.
5. Avisar al dueño de los créditos de ElevenLabs (plan gratuito insuficiente para 4 vídeos/día).
