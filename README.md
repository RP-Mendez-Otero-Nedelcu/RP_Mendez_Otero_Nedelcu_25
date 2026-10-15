# Food Court — Manolo's Big Bite

Juego arcade cenital para Robot Programming, realizado en Python/Pygame.
Manolo recorre cuatro niveles, desde 70 hasta 200 kg, con tres vidas compartidas
y un objetivo y un cronómetro propios por nivel. Comer le permite puntuar, pero aumenta su tamaño y dificulta esquivar.

## Instalar y ejecutar

Requisitos: **Python 3.10 o posterior**, Pygame 2.6.1 y una pantalla capaz de mostrar
una ventana de 1280 × 720. No se necesitan cuentas, servicios, audio ni archivos remotos.

Desde esta carpeta:

```sh
python -m pip install -r requirements.txt
python game.py
```

En Linux puede ser necesario usar `python3`. Se recomienda un entorno virtual:

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements.txt
python game.py
```

**El juego funciona sin internet una vez instalado Pygame.** Para instalarlo también
sin conexión, descarga previamente su wheel para la misma versión de Python,
sistema operativo y arquitectura del ordenador de destino:

```sh
python -m pip download -r requirements.txt -d wheels
# En el ordenador sin conexión, con esa carpeta wheels disponible:
python -m pip install --no-index --find-links wheels -r requirements.txt
```

No es un ejecutable autónomo: necesita Python y Pygame. El archivo `game.py` contiene
toda la lógica y los gráficos de sustitución; puede ejecutarse aunque falte `assets/`.

## Controles

| Tecla | Acción |
|---|---|
| Cualquier tecla, salvo Esc | Empezar desde la bienvenida |
| Flechas | Movimiento continuo ortogonal |
| Espacio | Dash ortogonal de 120 px; recarga de 4 segundos |
| P | Pausar / reanudar |
| R, Enter o Espacio | Reiniciar desde la pantalla final |
| Q | Salir desde la pantalla final |
| Esc / cerrar ventana | Salir |

Si se mantienen dos flechas, manda la última pulsada. Al soltarla, se retoma la
anterior: nunca se suman los dos ejes. Al perder el foco, el juego se pausa y borra
las teclas retenidas; se reanuda con P.

## Cuatro niveles y tres vidas

La campaña comienza con **3 vidas**. Completar un nivel abre el siguiente y no
recupera vidas. Los niveles no retroceden aunque el peso baje. El tamaño y la
velocidad de Manolo dependen del nivel, no de los cambios instantáneos de peso.

| Nivel | Peso inicial | Objetivo | Límite inferior | Tiempo base | Burger/pizza | Verdura | Golden burger |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 70 kg | 95 kg | 50 kg | 55 s | +1.200 g | −2.000 g | +4.800 g |
| 2 | 95 kg | 125 kg | 75 kg | 58 s | +1.600 g | −2.600 g | +6.400 g |
| 3 | 125 kg | 160 kg | 105 kg | 60 s | +2.000 g | −3.200 g | +8.000 g |
| 4 | 160 kg | 200 kg | 140 kg | 64 s | +2.400 g | −3.800 g | +9.600 g |

- Se pierde **una vida** si el tiempo llega a cero o el peso alcanza/baja del límite
  inferior del nivel. Si quedan vidas, se repite ese mismo nivel desde su peso
  inicial, tiempo base y centro del tablero, sin comida ni combo pendientes.
- Sin vidas aparece Game Over. R/Enter/Espacio reinicia toda la campaña con tres vidas.
- Alcanzar o superar el objetivo completa el nivel. El siguiente empieza desde su
  peso inicial: el excedente del último bocado no se arrastra. El peso máximo sí
  se conserva como puntuación de la campaña.
- La tercera comida basura seguida **duplica la recompensa normal de ese nivel**
  y reinicia el combo. Las verduras lo rompen. Una golden cuenta para el combo,
  pero siempre da su recompensa propia, incluso si es la tercera.
- Golden burger: velocidad ×1,5, halo intermitente y aparición cada 10–15 segundos.
- El primer acceso al nivel 2 añade **8 segundos**, una vez por campaña. Por tanto,
  el primer intento tiene 66 s y los reintentos 58 s. No se pueden acumular bonos.
- Los pesos se calculan en **gramos enteros**, sin errores de acumulación decimal.
  El HUD muestra kg con un decimal; los textos de colisión muestran los gramos.
- El cronómetro ya agotado tiene prioridad sobre las colisiones de ese fotograma.
  Una transición o pérdida de vida detiene inmediatamente las demás colisiones.

### Animaciones

Antes de cada nivel y en los reintentos se reproduce una **avalancha de comida de
2,6 segundos**, sobre un fondo rojo/naranja, con el rótulo **Level 1, 2, 3 o 4**,
objetivo, tiempo y vidas restantes. La pantalla indica si es un reintento.

Al completar el nivel 4, Manolo se hincha y **explota como un dibujo animado**:
su sprite se dispersa en partículas, con una estrella y onda expansiva. Después
de 2,8 segundos aparece la pantalla de victoria: **Manolo se gradúa de Robótica**,
vestido con toga, estola morada, birrete y borla dorada, y sosteniendo su diploma.
La pantalla muestra su título de graduado, los resultados y las opciones para
volver a jugar o salir. No hay un nivel 5. `preview_graduation.png` muestra el final.

Las animaciones no gastan tiempo ni vidas y no admiten colisiones. P pausa tanto
la partida como las animaciones; perder el foco también pausa. Se reanuda con P.
La explosión utiliza el sprite activo, incluidos los diseños externos de Manolo.

### Dificultad

| Nivel | Hitbox | Manolo | Comida | Intervalo de aparición | Verduras |
|---|---|---:|---:|---:|---:|
| 1 | 42 × 42 px | 260 px/s | 165 px/s | 1,00 s | 52% |
| 2 | 63 × 63 px | 240 px/s | 195 px/s | 0,78 s | 62% |
| 3 | 91 × 91 px | 215 px/s | 230 px/s | 0,56 s | 69% |
| 4 | 126 × 126 px | 175 px/s | 270 px/s | 0,40 s | 75% |

Se mantiene la mayor presencia de verduras y el tráfico creciente de la revisión
anterior. Las recompensas en gramos y los objetivos por nivel alargan la progresión.
La duración real depende del jugador y de los reintentos; no se garantiza una
victoria en un tiempo fijo. Todos los ajustes están en `LEVELS` dentro de game.py.
La resolución sigue siendo 1280 × 720 y el reloj limita el dibujado a 60 FPS.

### Nuevas mecánicas arcade

- **Pizza fiesta (niveles 3 y 4):** una pizza con corteza rosa, estrella y halo de
  chispas aparece por primera vez a los **12–15 segundos**. Al recogerla, todos
  los tomates y lechugas que están viajando se convierten en hamburguesas o
  pizzas, conservando su posición, carril y dirección. Durante **8 segundos**,
  las nuevas verduras, incluidas las oleadas, también aparecen como comida que
  engorda. Al terminar el contador vuelve a aparecer verdura; la comida ya
  transformada se mantiene. La pizza especial da la recompensa normal y cuenta
  para el combo. Un borde dorado y un contador indican el efecto; se intenta
  generar otra a los **18–22 segundos** de la aparición anterior, sin duplicados
  ni otra pizza especial mientras dure el efecto. Se puede combinar con el imán,
  que atrae también la comida transformada. El escudo, la hamburguesa imán y las
  golden burgers se conservan. Pausar congela el efecto y su calendario; perder
  una vida, cambiar de nivel o reiniciar lo elimina. `assets/party_pizza.png` es
  opcional, porque el juego ya incluye el dibujo.
- **Hamburguesa imán (niveles 3 y 4):** una hamburguesa con un imán azul y rosa y
  un halo celeste empieza a aparecer a los **4–6 segundos** de juego, entrando
  por uno de los carriles. Al recogerla da los gramos de una hamburguesa normal
  y cuenta para el combo; además activa **8 segundos de imán**. Las hamburguesas,
  pizzas y golden burgers a **300 px** o menos se desvían hacia Manolo a mayor
  velocidad. Las verduras, el escudo y la propia hamburguesa imán mantienen su
  recorrido normal. No se recogen alimentos a distancia: deben llegar hasta él.
  Los anillos celestes se mueven hacia Manolo y un contador muestra el tiempo
  restante. Las introducciones de los niveles 3 y 4 también presentan los poderes.
  Se intenta generar otra a los **14–18 segundos** de la aparición anterior,
  sin duplicados ni otra especial mientras dure el efecto; una entrada ocupada
  retrasa el intento. P y la pérdida de foco pausan el efecto, que se elimina
  al reintentar, cambiar de nivel o reiniciar la campaña. `assets/magnet_burger.png`
  es opcional: el juego ya incluye su dibujo pixel-art.
- **Dash (Espacio):** 120 px en 0,16 s, con recarga de 4 s. Sigue la última flecha
  mantenida o la última dirección de movimiento (abajo al comenzar). No atraviesa
  los límites del tablero y **no concede invulnerabilidad**. Las colisiones se
  comprueban durante todo el recorrido. La dirección se mantiene durante el dash.
- **Escudo azul:** aparece inicialmente a los 14–20 s y se intenta generar después
  cada 20–28 s, siempre desde fuera de pantalla. Absorbe una verdura sin perder
  peso ni combo; desaparece al bloquear o a los **12 s**. No se acumula ni se
  prolonga recogiendo otro. No protege contra el cronómetro.
- **Oleadas:** cada 12–18 s aproximadamente se lanzan verduras por 2, 3, 4 o 5
  carriles, según el nivel. Un aviso de **1 s** colorea los carriles afectados antes
  de la salida. Las verduras nacen fuera de pantalla y respetan sus direcciones.
  Si una entrada está ocupada se omite ese objeto para no superponer apariciones.
- **Últimos 10 segundos:** borde rojo pulsante, cuenta atrás grande a la derecha
  y un intervalo de aparición normal un 25% menor (aproximadamente 33% más objetos
  por segundo). Los avisos y objetos siguen siendo visibles.
- El HUD muestra la recarga del dash y los segundos de escudo. Habilidades, oleadas
  y apariciones se pausan con P y se reinician al cambiar de nivel o perder una vida.
- `assets/shield.png` es opcional; se incluye un escudo dibujado si falta.

### Geometría 6 × 6 y assets de Stitch

El tablero es **lógico**: Manolo no salta entre casillas. Para acomodar los seis
carriles se fija una intersección de **420 × 420 px**, de **(430,150) a (850,570)**,
con carriles de **70 px**. Este tamaño sustituye la propuesta antigua de 360 × 360
para el mapa 3 × 3. Todo el rectángulo de Manolo queda dentro del área, incluso al crecer.

| Entrada | Carriles (numeración desde 1) | Centro en píxeles | Movimiento |
|---|---|---|---|
| Norte | Columnas 1, 3, 5 | x = 465, 605, 745 | Hacia abajo |
| Sur | Columnas 2, 4, 6 | x = 535, 675, 815 | Hacia arriba |
| Oeste | Filas 1, 3, 5 | y = 185, 325, 465 | Hacia la derecha |
| Este | Filas 2, 4, 6 | y = 255, 395, 535 | Hacia la izquierda |

Todos los objetos nacen completamente fuera de pantalla: x = −40/1320 o
y = −40/760, según su dirección. Las calles verticales son escaleras mecánicas;
las horizontales usan baldosas beige. El HUD ocupa los primeros 86 px.

La carpeta `assets/` es relativa a `game.py`, no al directorio desde el que se ejecuta.
Los assets externos de Stitch no estaban adjuntos: se incluyen gráficos pixel-art
procedurales originales, y se sustituirán automáticamente por estos archivos:

```text
assets/
  background.png       # 1280 × 720; respetar la geometría anterior
  manolo_level1.png    # PNG transparente y personaje claramente morado
  manolo_level2.png
  manolo_level3.png
  manolo_level4.png
  manolo_graduate.png  # opcional; PNG transparente para la celebración final
  burger.png
  pizza.png
  golden_burger.png
  magnet_burger.png    # opcional; hamburguesa con imán para los niveles 3 y 4
  party_pizza.png      # opcional; pizza con estrella que transforma las verduras
  tomato.png
  lettuce.png
  shield.png
  font.ttf             # opcional; si falta se usa la fuente incluida en Pygame
```

También se admiten los nombres anteriores `manolo_phase1.png` a `manolo_phase4.png`
si no existe el correspondiente archivo `manolo_levelN.png`.

Los sprites se escalan al tamaño de la hitbox; los alimentos miden 34 × 34 px.
Conviene evitar márgenes transparentes grandes. Se recomienda proporción cuadrada
para los personajes y alimentos. Un archivo ausente o ilegible activa el fallback.
No se descarga ningún recurso durante el juego. Los comentarios del código están en inglés.

## Organización del código y comprobaciones

- `Jugador`: peso, niveles, tamaño y movimiento restringido.
- `Comida`: generación fuera de pantalla y desplazamiento por carriles.
- `Obstaculo(Comida)`: tomate/lechuga con penalización.
- `Juego`: pantallas, entrada, cronómetro, apariciones, colisiones, HUD y reinicio.

Las posiciones usan decimales y las colisiones se comprueban en pasos de como máximo
1/120 s, evitando que un objeto rápido atraviese al jugador entre dos fotogramas.
Tras una interrupción larga del sistema se limita la recuperación de movimiento a
0,25 s y se evitan ráfagas de apariciones; el cronómetro sí descuenta el tiempo real.

```sh
python -m unittest -v test_game.py
python game.py --smoke-test --seed 7 --screenshot preview.png
python game.py --seed 7
```

Las pruebas verifican los cuatro niveles, las tres vidas, los reintentos,
las recompensas en gramos, el combo, la golden, el bonus no repetible, la pausa de
las animaciones, la explosión previa a la victoria, el reinicio, los carriles,
las colisiones, los límites de movimiento, las verduras y el renderizado. También
verifican dash, escudo, oleadas, pausa de habilidades, tráfico de urgencia y
la hamburguesa imán de los niveles 3 y 4: aparición, atracción selectiva, colisiones,
duración, pausa y reinicio del efecto. También verifican la pizza fiesta,
la conversión de verduras existentes y nuevas, las oleadas, la expiración y
la combinación de ambos poderes sin errores de colisión ni puntuación.

El vídeo de gameplay se entrega por separado como `demo.mov` en Aula Global.
No se incluye en este repositorio de código. La grabación dura aproximadamente
2 minutos y 31 segundos y muestra la partida y la pantalla de victoria.
`animations.mp4`, si se usa, es una vista previa independiente de escenas de prueba
con las animaciones; tampoco se incluye aquí. Las capturas PNG muestran el juego.

## Entregables del PDF de Robot Programming

Fuente: `DELIVERABLE.GAME_AI_PR.pdf`, First Assessment, Prof. Sofía Die-Pancorbo.
El PDF indica tener el juego funcional **antes de la clase del 16 de octubre**.
El sufijo exigido para el repositorio es `_25`; se conserva tal como aparece en el enunciado.

| Requisito de juego del PDF | Implementación |
|---|---|
| Welcome Screen que espera una tecla | Estado `welcome` |
| Control por teclado | Flechas, prioridad de última tecla |
| Obstáculos/enemigos automáticos | Tomates y lechugas en `Obstaculo` |
| Consecuencias de colisión | Cambios de peso y fin de partida |
| Score system / Current score | Peso visible permanentemente en el HUD |
| End Game Screen y volver a jugar/salir | Estado `end`, máximo alcanzado y controles |
| Dificultad creciente y reloj | Cuatro niveles, tres vidas y `Clock.tick(60)` |
| Jugador morado | Manolo, camiseta morada en todas las niveles |
| Tamaño de pantalla constante | 1280 × 720, ventana no redimensionable |

La entrega académica incluye además estos pasos que debe completar el grupo:

1. Formar un grupo de **3 personas** y registrarlo en **Aula Global**.
2. Crear un repositorio de GitHub llamado **`RP_Surname1_Surname2_Surname3_25`**,
   sustituyendo los apellidos por los de los integrantes.
3. Crear las ramas **`Game`** y **`ROS`**. El PDF exige `game.py` en la **rama Game**;
   no exige una carpeta llamada Game. Incluir también README, requirements y assets.
4. Compartir el repositorio con los compañeros y con **sdie@ing.uc3m.es**.
5. Subir un vídeo corto MP4 del juego y su gameplay a **Aula Global**. El vídeo
   `demo.mov` va separado del repositorio; subidlo directamente a Aula Global.

Estos archivos no crean ni publican un repositorio, no invitan a terceros y no registran
el grupo en Aula Global. No se ha implementado código ROS: el PDF solo pide crear su rama.

Ejemplo para un repositorio local nuevo, tras configurar Git y estando en esta carpeta:

```sh
git init -b main
git add game.py README.md requirements.txt assets test_game.py .gitignore
git commit -m "Add Food Court arcade game"
git branch ROS
git switch -c Game
# Conectar y subir al repositorio que haya creado el grupo:
# git remote add origin URL_DEL_REPOSITORIO
# git push -u origin main
# git push -u origin ROS
# git push -u origin Game
```

Si ya tenéis repositorio, copiad los archivos a su rama `Game` y conservad su historial.
No ejecutéis `git init` sobre otro proyecto. Incluid los créditos y licencias de los
assets externos cuando sustituyáis los gráficos de fallback.
