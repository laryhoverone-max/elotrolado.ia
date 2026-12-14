> **🛠️ SI INSTAGRAM DA «could not process the video (container status ERROR)» (pasó el 14-dic con metro_p1):** no es el formato. Haz una copia re-codificada con otro nombre (`ffmpeg -i videos/SLUG.mp4 -c:v libx264 -preset veryfast -crf 18 -profile:v high -level 4.0 -pix_fmt yuv420p -r 30 -c:a aac -b:a 160k -ar 44100 -ac 2 -movflags +faststart videos/SLUGb.mp4` y `cp videos/SLUG.jpg videos/SLUGb.jpg`), súbela, espera el 200 y publica con esas URLs nuevas. Así se arregló a la primera.
>
> **🗳️ REGLA DEL DUEÑO (13-dic) — OBLIGATORIA EN TODAS LAS PARTES 2, 3, 4…:** el vídeo **empieza SIEMPRE con la voz diciendo qué opción ganó, con emoción**: la primera escena tiene que empezar con «[excited] ¡Habéis escogido la A!» (o «¡Habéis escogido la B!») y justo después la frase gancho de esa parte, que cuenta lo que pasa al hacer esa opción. Ejemplo: «[excited] ¡Habéis escogido la B! [serious] Finges que bebes. El agua te cae por dentro de la manga…». Además, la primera escena lleva la pastilla «HABÉIS ESCOGIDO · A» (naranja) o «HABÉIS ESCOGIDO · B». Si nadie votó y la opción la eligió Claude, se dice igual (regla del 30-nov), pero nunca se inventan cifras de votos. La parte 1 no lleva esta frase.
>
> **📅 PEDIDO DEL DUEÑO (13-dic, 18:25): «hace falta que hagas 3 historias nuevas».** Mañana 14-dic: **12:00 metro_p1 (El metro) · 15:00 playa_p1 (La playa) · 19:00 peluqueria_p1 (La peluquería)**, todas parte 1 con el molde de El autobús. Ya están hechas (vídeo, miniatura y guion) y en cola.json: solo hay que publicarlas a su hora. El autobús y El súper siguen después. Las 3 series nuevas están en series.json (metro, playa, peluqueria) y sus escenas en motor2d.py.
>
# Contexto del proyecto @elotrolado.ia (léelo entero antes de hacer nada)

> **📅 PEDIDO DEL DUEÑO PARA HOY 10-DIC:** 12:00 noria_p2 · **15:00 autobus_p2** · **19:00 super_p1 (El súper, historia NUEVA)**. Los tres ya están hechos y en cola.json: no hagas otros vídeos para estas franjas.
>
> **🏆 MODELO A SEGUIR (dueño, 10-dic): «El autobús fue todo un éxito, así deberían ser todos».** `guiones/autobus_p1.json` es la PLANTILLA de todos los vídeos nuevos. Datos: 1.458 de alcance, 28 s de media vista, 27,6 % de saltos (el mejor), 100 ❤️, 37 comentarios, 10 guardados (los demás 2D: 1-2). Qué lo hizo funcionar, y hay que repetirlo:
> 1. **Primera frase de 1 línea, rara y que se entiende sola**, sin presentación: «Todos los pasajeros se han quedado dormidos a la vez. Todos menos tú.» (~6 s).
> 2. **Sitio cotidiano** que todos conocen (autobús, metro, súper, colegio, ascensor, sala de espera…) y **una regla simple que tú rompiste sin querer** (no bebiste el agua que daban gratis) → el espectador entiende al instante por qué le pasa a él.
> 3. **El malo aparece pronto y con cara de malo**, con una frase corta y cotidiana que da miedo («¿Tú no te has bebido el agua?»).
> 4. **Un aliado misterioso por el móvil** con una orden concreta y un número («Asiento catorce. No estoy dormida. Cuando pare, corre»).
> 5. **Giro de grupo**: muchos personajes hacen lo mismo A LA VEZ (abren los ojos, se giran) y hablan con una sola voz; uno solo es la excepción.
> 6. **Frases muy cortas**, 7 escenas, ~60 s, detalles concretos y visuales (pipas, cabeza caída, «ninguno ronca»).
> 7. **Dilema A/B fácil de entender**: una opción de huida física arriesgada vs. una de engaño/aliado. Final de voz: «Vota con un me gusta en la A o en la B, y sígueme…». Caption: frase gancho + «¿A o B? Vota con ❤️ en el comentario A o B. Guárdalo para la parte N y envíaselo a…».
> Las series nuevas deben seguir este molde; las que ya están en marcha (crucero, noria) adaptan lo que puedan (frases cortas, giro de grupo, aliado, regla).

> **⭐⭐ ESTILO PREDETERMINADO DESDE EL 8-DIC-2026 (aprobado por el dueño: «me gusta cantidad»): 2D PLANO DE DÍA** con buena luz y colores vivos, mucho movimiento (personajes que andan, miran, parpadean, sudan; cámara que se mueve; objetos que se mueven), subtítulos ABAJO (palabra actual en amarillo), SIN marca de agua, miniatura con el título grande amarillo ABAJO y centrado. Motor: **`motor/motor2d.py`** (guion con `"estilo": "2d-dia"`; ejemplos `guiones/crucero_p1.json` y `guiones/noria_p1.json`). Render ~9 min por vídeo de 1 min (2 CPU), no necesita Blender. Para una historia en un sitio nuevo, añade una función `esc_xxx` en motor2d.py y regístrala en `ESC`. El 3D (Blender) y el 2D nocturno antiguo quedan solo como referencia.
>
> **📲 PEDIDO POR EL DUEÑO (9-dic):** después de publicar cada Reel, mandarle por el chat (SendUserFile) el vídeo y la miniatura.
>
> **😠 PERSONAJES MALOS (pedido del dueño 8-dic):** si un personaje es malo o inquietante, ponle **cara de malo / de enfado** (en motor2d: `"malo": true` en su spec → cejas en V, ojos entornados, sonrisa torcida). Si la historia todavía no quiere revelar que es malo, no hace falta: respeta siempre la historia.

> **📝 PEDIDO POR EL DUEÑO (7-dic) — OBLIGATORIO EN TODOS LOS VÍDEOS:** (1) **subtítulos ABAJO** (no arriba), palabra actual en amarillo; (2) **SIN marca de agua** @elotrolado.ia; (3) **miniatura con el título en letras grandes amarillas, ABAJO y centrado** + pastilla roja «PARTE N» (ya hecho en `motor/motor.py` → `miniatura()`); (4) **más movimiento** (personajes que andan, miran, parpadean; cámara que se mueve). Le gustó el **2D plano de día con colores vivos** (`motor/prueba2d_dia.py`, prueba «El crucero», 31 s, sin audio); esperando su visto bueno final para usarlo en los vídeos.

> **▶️ PAUSA QUITADA el 8-dic-2026 a las 18:40.** NUEVOS HORARIOS pedidos por el dueño: **12:00, 15:00 y 19:00** (hora de Canarias), 3 vídeos al día. La tarea programada se ejecuta a las 11:50, 14:50 y 18:50.

> **🧸 PRUEBA PENDIENTE DE APROBACIÓN (4-dic, 23:00): MUÑECOS SENCILLOS.** Al dueño siguen sin gustarle los personajes realistas («movimiento extraño e incoherente») y pidió una versión más sencilla con movimiento más natural. Hecho: `motor/sencillo.py` (formas redondeadas, ojos grandes; pasos calculados con la distancia recorrida, sin ruido aleatorio, miradas con pausas, anticipación en sustos, la cabeza gira antes que el cuerpo). Se activa con `"muneco": "sencillo"` en el guion y se renderiza con `FPS3D=30` (antes 15 + mezcla de fotogramas = tirones). Muestra: `guiones/prueba_sencillo.json` (27 s; render EEVEE ~85 min con 2 CPU). Acción nueva: `"luego": "mirar"` tras andar; `"empieza"` (s) para girar/andar. **Hasta que el dueño la apruebe, los vídeos siguen como estaban.**

> **🧠 MEMORIA EN EL RENDER (5-dic):** con 2 escenas a la vez Blender se queda sin memoria (sobre todo en `calle` con 2+ personajes) y muere a los pocos fotogramas. Ahora cada intento **reanuda** desde los PNG ya hechos, y conviene lanzar el render con **`SLOTS3D=1`** (una escena cada vez, ~5 fotogramas/min ≈ 3 h para 85 s). Si `motor.py` acaba con «Fallo en el render 3D», basta con relanzarlo: aprovecha lo hecho.

> **🎬 NUEVO FORMATO (2-dic, 23:50) — MUESTRA `guiones/ascensor_p1.json` / `videos/ascensor_p1.mp4` PENDIENTE DE APROBACIÓN DEL DUEÑO.** Estilo copiado de @paralisisaldormir (ver `referencia/paralisisaldormir/ANALISIS.md`): `"formato": "tu"` (narración en 2ª persona, 95-120 s, final «¿Qué haces? La A… O la B… Sígueme para ver cómo sigue», tarjetas A/B con imagen), personajes estilizados low-poly, efectos `efectos`+`anclas` (halo, anillo, digitos, cuenta, parpadeo, temblor, movil, rojo). Render ~30 min por vídeo (no cabe en los 10 min de la tarea: hay que dejar los vídeos hechos con antelación en la cola). Cada vídeo gasta ~1.500 créditos de voz.

> **✅ ESTILO APROBADO POR EL DUEÑO (3-dic): la versión 2 de `ascensor_p1` (personajes estilizados + EEVEE 1080p) «la ve bien». Todos los vídeos nuevos, así.**
>
> **🧍 CAMBIOS PEDIDOS POR EL DUEÑO (3-dic, al ver la muestra `ascensor_p1`):** le gustaron la historia y la ambientación; NO le gustaron los muñecos (no se parecían a los de @paralisisaldormir y les faltaba movimiento) y pidió más calidad. Hecho el 3-dic:
> - **Personajes estilizados** (`motor/humano.py`): ropa como capa con volumen (camiseta+pantalón alisados, bajos rectos), **chaqueta abierta** opcional (`"chaqueta": [r,g,b]` en `protagonista` o en `quien`), zapatos con volumen, pelo de una pieza pegado a la cabeza, cejas, cabeza y manos algo más grandes.
> - **Movimiento**: todos respiran, cambian el peso, mueven brazos y cabeza y **parpadean**. Ciclo de andar nuevo. Acciones nuevas: `mirar` (mira a todos lados, nervioso), `pulsar` (aprieta un botón que tiene delante, varias veces), `asustarse` (+`"en"`: fracción de la escena en que se asusta; levanta las manos), `correr`, `retroceder`. Con `pose: brazo_arriba` saluda moviendo la mano. Si una acción de andar no lleva `mira`, el personaje mira hacia donde camina. Poned personajes en casi todas las escenas (la referencia casi siempre enseña a alguien).
> - **Calidad**: el 3D se renderiza con **EEVEE** (luces de verdad: plafones, farolas, lámparas; sombras suaves) y el vídeo sale a **1080×1920**, CRF 17. Variables: `MOTOR3D=workbench` (rápido, solo para probar encuadres), `MUESTRAS3D` (3 por defecto), `PASO3D=N` (renderiza 1 de cada N fotogramas, para previas).
> - **Tiempo de render con EEVEE: ~2 h para un vídeo de 100 s** (2 CPU). Hay que hacer los vídeos con mucha antelación y dejarlos en la cola; no cabe en una ejecución normal de la tarea.
> - Para revisar encuadres sin gastar horas: `MOTOR3D=workbench python3 motor/motor.py guion.json voz.mp3 x.mp4 --muestras 20,27`.

> **▶️ PAUSA QUITADA por el dueño el 3-dic-2026 a las 09:45.** Se vuelve a publicar con el estilo nuevo aprobado. `ascensor_p1` está en la cola para el 3-dic a las 15:00.
>
> **💳 ELEVENLABS EN PLAN CREATOR (3-dic, 21:18):** el dueño subió de plan. 121.299 créditos/mes, se renuevan el 3 de cada mes (próximo: 3-ene-2027). Un vídeo nuevo gasta ~1.500 → caben ~80 vídeos/mes (~2-3 al día): si a final de mes no llegan, avisa al dueño. Regla que sigue valiendo: si no hay vídeo en la cola y no hay créditos suficientes, no publiques; avisa **una vez al día** y apúntalo en registro.md.
>
> **⏱️ CÓMO ENCAJAR EL RENDER (~2,5 h por vídeo) EN LA TAREA PROGRAMADA:** al empezar la ejecución, si hay que hacer un vídeo nuevo, haz primero guion + voz y lanza el render en segundo plano (`nohup`); publica lo que haya en la cola a su hora; después espera a que termine el render y deja el vídeo nuevo en `cola.json` con `publicar` = la siguiente franja (sube el mp4/jpg y espera a que GitHub Pages responda 200). Así cada ejecución publica lo hecho por la anterior. Si una franja se queda sin vídeo, no pasa nada: no publiques dos vídeos en la misma ejecución para recuperar.

> **⚠️ PEDIDO POR EL DUEÑO (2-dic, 22:00) — OBLIGATORIO:**
> 1. **Personajes 3D REALISTAS** (cuerpo humano de MakeHuman, con manos y dedos, proporciones de persona normal). Ya es lo que hace el motor por defecto (`motor/humano.py`). No volver a los muñecos.
> 2. **Historias con GIROS INESPERADOS**, interesantes y llamativas. Cada parte necesita un giro que nadie vea venir (ej.: "la chica muerta era yo").
> 3. **Que enganche desde el primer segundo**: la primera frase es la más fuerte y se entiende sola.
> 4. **NO SUSURRAR AL PRINCIPIO de los vídeos** (no le gusta). Nunca empezar con `[whispers]`; usar `[serious]`, `[intense]`, `[nervous]` o nada. Mejor evitar `[whispers]` en todo el vídeo.

> **⚠️ DESDE EL 2-DIC-2026 TODOS LOS EPISODIOS NUEVOS SE HACEN EN 3D** (lo pidió el dueño). Donde la tarea programada dice "formato de guiones/llamada_p1.json", usa en su lugar **`guiones/vecino_p3.json`** (formato 3D con personajes realistas) y sigue la sección **"ESTILO 3D"** de abajo. Antes de renderizar: `pip install --break-system-packages bpy`. Revisa con `--muestras` antes del render final (~7 min). Si el render te hace llegar unos minutos tarde, publica igualmente en cuanto esté listo.

Última actualización: 2-dic-2026 (estilo 3D). Escrito por Claude para continuar el trabajo en un chat nuevo.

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

## ⭐ ESTILO 3D (pedido por el dueño el 2-dic-2026) — OBLIGATORIO EN TODOS LOS VÍDEOS NUEVOS
El dueño mandó un vídeo de referencia (cuenta viral de terror, 56 mil ❤️) y pidió que los vídeos nuevos sean así, **manteniendo el final A/B y los comentarios de votación**:
- Animación **3D** con muñecos sencillos tipo Sims/Roblox, escenarios con texturas (hormigón, papel pintado, azulejo, madera…), **cámara que se mueve** por la escena (avanza, gira, sube) y **subtítulos ARRIBA** en grupos cortos de 2-4 palabras que se encienden palabra a palabra. Narrador en primera persona.
- Se hace con **Blender** (`motor/motor3d.py`, motor Workbench, sin GPU). Lo llama `motor/motor.py` solo: basta con poner `"estilo": "3d"` en el guion y escenas `"tipo": "3d"`. Las escenas `eleccion` y `continuara` se quedan como antes, con un fondo 3D desenfocado detrás.
- **Antes de renderizar, en cada ejecución nueva:** `pip install --break-system-packages bpy` (1-2 min). El render necesita `xvfb-run` (ya instalado); motor.py lo lanza solo.
- **Tiempo:** el render de un vídeo de ~40 s tarda ~7 min (el 3D se renderiza a 15 fps y se funden fotogramas). Ojo con la hora: empezar a renderizar en cuanto esté la voz.
- **Ejemplo completo:** `guiones/vecino_p3.json` (personajes realistas). Usarlo como plantilla (en vez de llamada_p1.json).
- **Personajes (realistas):** en `protagonista` o en `quien` como objeto: `sexo` (hombre|mujer), `edad` (nino|joven|adulto|anciano), `piel` (clara|media|morena|oscura|palida o [r,g,b]), `pelo` [r,g,b], `peinado` (corto|largo|coleta|rizos|calvo), `camiseta`, `pantalon`, `zapatos` [r,g,b], `manga` (larga|corta), `pierna` (larga|corta), `vestido` (true = falda larga), `peso` (-1..1), `musculo` (0..1), `raza` (caucasico|africano|asiatico|mezcla), `ojos`. Atajos de `quien`: prota, doble (= prota), anciano, nina, sombra. Ejemplo completo: `guiones/vecino_p3.json`. La ropa es una capa aparte suavizada (no marca el cuerpo). Para muñecos antiguos: `"munecos": true` en la escena.
- Poses: de_pie, sentado, brazo_arriba, senala, brazos_cruzados, manos_cara, telefono, tumbado. Acciones: quieto, habla (mueve la mandíbula), andar/acercarse (+hasta), girar (+giro), temblar.
- Render con personas realistas: ~1 s por fotograma (unos 9-10 min por vídeo).
- Campos de una escena 3D: `set` (piscina | habitacion | pasillo [+ "largo" en metros] | bunker | calle | bosque), `luz` (dia | tarde | noche | tenue), `props` (cama [+"debajo":true = ojos y mano bajo la cama], ventana [+"ojos"], puerta, armario, mesa, silla, lampara, trampilla, escalera, radio, monitores, ascensor, telefono, cuna, espejo; como texto o {"p":..., "pos":[x,y], "rot":grados}), `personajes` (quien: prota | doble | sombra (negra, ojos blancos) | anciano | nina | {piel, pelo, peinado, camiseta, pantalon, ojos, altura}; `pos` [x,y]; `mira` en grados (0 = mira hacia la cámara, que por defecto está en -Y mirando a +Y; 180 = de espaldas); `pose` de_pie | sentado | brazo_arriba | senala | brazos_cruzados | manos_cara | tumbado (+"z" altura); `accion` quieto | habla | andar/acercarse (+"hasta":[x,y]) | girar (+"giro") | temblar), `camara` (desde, hasta, hacia, mira_fin, lente) y como siempre `voz`, `subtitulo`, `pills`, `tension`.
- Medidas útiles: habitación x de -2.5 a 2.5, y de -1.5 a 4.5, techo 2.7. Pasillo ancho 2.6, de y=-2 a y=largo-2 (¡la cámara no puede pasar de la pared del fondo!). Altura de ojos de una persona ≈ 1.6.
- **Miniatura 3D:** `"miniatura": {"escena": N, "momento": 0.75}` → usa un fotograma de esa escena; elegir un plano de cuerpo entero (los primeros planos quedan tapados por el título).
- **Revisar siempre con `--muestras`** (renderiza solo las escenas de esos segundos) antes del render final: cámara dentro del escenario, personajes mirando bien, que no salga negro.
- Para variedad entre series: cambiar `set`, `luz`, paleta (tinte suave) y ropa/pelo del protagonista. Si una historia pide un sitio nuevo, añadir una función `set_xxx` en motor3d.py.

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
**12:00, 15:00 y 19:00** (cambiado por el dueño el 8-dic-2026; antes 15:00, 18:00, 21:00 y 00:00).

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
