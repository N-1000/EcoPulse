# Demo pública en Oracle Cloud (Ampere A1)

Backend FastAPI de EcoPulse con MuadDib respondiendo solo con Nivel 0 y Nivel 1. Nivel 2 queda apagado porque la VM no tiene `ANTHROPIC_API_KEY`: toda escalada cae en `fallback_seguro` con el motivo `api_key_ausente`, sin costo. Reemplaza al Space de Hugging Face, retirado del repo.

Los nombres de archivos, del servicio (`ecopulse-demo`) y de la imagen (`ecopulse-demo:actual`) son provisionales.

## Topología

```
visitante ──HTTPS──> Caddy (VM, :80/:443) ──HTTP──> uvicorn (contenedor, --network host, 127.0.0.1:8000)
```

Caddy corre en el host como servicio del paquete oficial. El backend corre en Docker con `--network host` y uvicorn escucha solo en `127.0.0.1`. La topología está fijada así porque `--forwarded-allow-ips 127.0.0.1` solo es correcto si el peer TCP que ve uvicorn es Caddy en el mismo host. Con Caddy en otro contenedor sobre una red bridge, el peer sería la IP del bridge (por ejemplo 172.17.0.1): uvicorn no confiaría en el header y todos los visitantes compartirían un solo contador. Si se cambia la topología, hay que cambiar también `--forwarded-allow-ips` y el test.

El límite de 20 por minuto queda por IP real del visitante en dos capas:

1. Caddy descarta el `X-Forwarded-For` que manda el cliente y escribe la IP del peer TCP (`header_up X-Forwarded-For {remote_host}`, explícito y sin depender del default de Caddy).
2. uvicorn solo lee ese header si el peer es 127.0.0.1. Si alguien le llegara directo desde otra dirección, el header se ignora. Si un proxy agregara su entrada en vez de reemplazar el header, uvicorn cuenta la entrada que agregó el proxy, que es la de más a la derecha.

`backend/tests/test_limite_detras_de_proxy.py` levanta uvicorn con la línea `CMD` exacta de este `Dockerfile` y prueba las dos capas. La capa de Caddy solo corre si `caddy` está instalado (el CI lo instala). Se lo vio fallar con tres mutaciones del `CMD`: `--forwarded-allow-ips "*"`, `--no-proxy-headers`, y quitar el flag explícito mientras el entorno trae `FORWARDED_ALLOW_IPS=*`. Ese último caso existe porque `app.env` entra al contenedor con `--env-file`, y uvicorn toma esa variable como default si el flag no está.

`--workers 1` es obligatorio: slowapi guarda los contadores en la memoria del proceso, así que con N workers el límite real sería N×20.

## Lo que hacés vos en la consola de Oracle

1. Crear la cuenta en Free Tier y no pasarla a Pay As You Go. Mientras siga en Free Tier, Oracle no cobra.
2. Crear la instancia `VM.Standard.A1.Flex` con imagen Canonical Ubuntu 24.04 (aarch64). El tamaño recomendado está en la sección de riesgos. Si aparece "out of host capacity", probá otro availability domain o reintentá más tarde.
3. En la Security List (o NSG) de la VCN, agregar ingress TCP 80 y 443 desde `0.0.0.0/0`. El 8000 no se abre nunca.
4. Apuntar un nombre DNS (registro A) a la IP pública de la VM. Caddy necesita un nombre para sacar el certificado. Si no tenés dominio, sirve un subdominio gratuito de un servicio de DNS dinámico.
5. Crear un token fine-grained de GitHub con acceso solo a `N-1000/MuadDib`, permiso Contents: read-only y vencimiento corto. Se usa solo durante el build y no queda en la imagen ni en disco. Revocalo después del deploy.

## En la VM

```bash
git clone https://github.com/N-1000/EcoPulse.git && cd EcoPulse
git checkout <rama o commit a publicar>
sudo bash deploy/oracle/arranque.sh demo.tu-dominio.com
```

`arranque.sh` hace todo de forma idempotente:

- instala Docker y Caddy (del repo oficial de Caddy, porque el paquete de Ubuntu 24.04 es la 2.6);
- abre 80 y 443 en iptables antes del `REJECT` que traen las imágenes Ubuntu de Oracle, y lo persiste;
- crea `/etc/ecopulse-demo/app.env` desde `app.env.example` y se niega a seguir si encuentra `ANTHROPIC_API_KEY`;
- construye la imagen desde `git archive HEAD`, así que nunca entra un archivo sin commitear;
- instala el servicio de systemd y el Caddyfile;
- espera `/health/ready`, confirma `nivel2_configurado: false` y que el 8000 no escuche en todas las interfaces.

Para actualizar, hacé `git pull` y corré el mismo comando.

Después, desde tu PC y no desde la VM:

```bash
python deploy/oracle/verificar_limite.py https://demo.tu-dominio.com
```

El script manda 21 pedidos, cada uno con otra IP inventada en `X-Forwarded-For`, `X-Real-IP` y `Forwarded`. El pedido 21 tiene que recibir 429. Es la verificación sobre la infraestructura real; el test de CI no reemplaza esto.

Por último, en GitHub, cambiá la variable de repo `DEMO_API_URL` a `https://demo.tu-dominio.com` y volvé a correr el workflow de Pages.

## ClickHouse (opcional)

Sin variables `CLICKHOUSE_*` la demo sale "sin datos": los nodos aparecen inactivos, las gráficas y el chat lo dicen, y la guía horaria muestra la foto del 20 de septiembre de 2026 avisando que no es en vivo. Para mostrar datos, editá en la VM el archivo que creó `arranque.sh`, descomentá solo las variables que vayas a completar (una variable descomentada y vacía pisa el valor por defecto, y con `CLICKHOUSE_PORT=` o `CLICKHOUSE_SECURE=` vacíos el backend no arranca) y reiniciá:

```bash
sudoedit /etc/ecopulse-demo/app.env
sudo chown root:root /etc/ecopulse-demo/app.env && sudo chmod 600 /etc/ecopulse-demo/app.env
sudo systemctl restart ecopulse-demo
curl -s http://127.0.0.1:8000/health   # "clickhouse":"conectado"
```

El archivo tiene la contraseña: tiene que quedar `root:root` con permisos `600` y no se copia al repo. Docker lo lee con `--env-file`, que toma cada línea al pie de la letra: sin comillas alrededor del valor y sin comentarios al final de la línea. Usá una cuenta de ClickHouse de solo lectura. No está probado en una VM real con ClickHouse conectado.

## Riesgos y pendientes

**Límites de la A1, corregidos.** La documentación vigente de Oracle da 1.500 OCPU-hora y 9.000 GB-hora por mes para A1, equivalentes a 2 OCPU y 12 GB, no 4 OCPU y 24 GB (ver [Always Free Resources](https://docs.oracle.com/en-us/iaas/Content/FreeTier/resourceref.htm)). Para esta demo alcanza igual: el backend usa alrededor de 1,4 GB.

**Recuperación por inactividad.** Según la misma página, Oracle puede recuperar una instancia Always Free si durante 7 días se cumplen las tres condiciones: CPU en el percentil 95 por debajo del 20 %, red por debajo del 20 % y, solo en A1, memoria por debajo del 20 %. Una demo con poco tráfico cumple CPU y red seguro. La memoria es la única que se controla sin trucos: con 12 GB, 1,4 GB del backend más el sistema queda cerca del 15 % y la instancia cuenta como inactiva. Con 1 OCPU y 6 GB, la misma carga queda alrededor del 25–30 %. Es una estimación: medilo con `free -m` después de arrancar, y si queda cerca del 20 % bajá a 4 GB. No conviene inflar la CPU o la red con un proceso de relleno: va contra el espíritu de la política y Oracle ya cambió estos umbrales antes. Si la recuperan, se recrea la VM y se corre `arranque.sh` de nuevo; la IP pública cambia y hay que actualizar el DNS.

**Paridad x86 vs ARM: no medida.** Las 562/562 decisiones iguales se midieron en x86 con AVX2, y comparaban ONNX fp32 contra torch. Acá va torch en aarch64, que usa otros kernels de CPU, y nada garantiza que los embeddings salgan bit a bit iguales a los de x86. Con 103 de 562 decisiones a menos de 0,01 del umbral (hallazgo 69 de MuadDib), una diferencia numérica chica puede cambiar decisiones de Nivel 1. Antes de publicar el link hay que correr en la VM el mismo corpus que en x86 y comparar decisión por decisión, con los pasos de abajo.

### Cómo medir la paridad

El script es `paridad_entre_maquinas.py`, del repo privado de MuadDib. No se copia a este repo.

1. En la PC, desde la carpeta de MuadDib (clonada al lado de la de EcoPulse), con EcoPulse en el mismo commit que se publica. Se corre con el Python de `backend/.venv`, no con `uv run`: el entorno de MuadDib tiene otras versiones.

   ```bash
   ../EcoPulse/backend/.venv/Scripts/python.exe paridad_entre_maquinas.py generar --config ../EcoPulse/backend/app/muaddib_client --salida referencia.json
   ```

2. En la VM, después de `arranque.sh`, crear una carpeta fuera del clon y copiarle desde la PC solo el script y `referencia.json` (el repo de MuadDib no va a la VM):

   ```bash
   mkdir -p ~/paridad                                                          # en la VM
   scp paridad_entre_maquinas.py referencia.json ubuntu@<IP de la VM>:paridad/  # en la PC
   ```

   Después, en la VM, desde la carpeta `EcoPulse`, sumar los 4 YAML y correr la comparación con la imagen ya construida:

   ```bash
   cp backend/app/muaddib_client/{config,rules_nivel0,entities,canonical}.yaml ~/paridad/
   chmod -R a+rX ~/paridad   # el contenedor corre como uid 1000, no como tu usuario
   sudo docker run --rm --network none -v "$HOME/paridad:/paridad:ro" ecopulse-demo:actual \
     python /paridad/paridad_entre_maquinas.py comparar --config /paridad --referencia /paridad/referencia.json
   echo "salida: $?"
   ```

   El comando reemplaza el `CMD` de la imagen, así que no levanta uvicorn ni toca el servicio. `intent_router` y el modelo salen de la imagen (`HF_HUB_OFFLINE=1` ya viene puesto), por eso puede correr sin red.

| Salida | Significado |
|---|---|
| 0 | Paridad: todas las decisiones iguales. |
| 1 | Alguna decisión cambia; el script imprime cuáles. |
| 2 | Sin veredicto: no coinciden la config, el código de `intent_router` o la revisión del modelo. |

Leer siempre lo que imprime, no solo el número: un traceback (por ejemplo, el modelo no cargó) sale con 1 sin ninguna línea `DISTINTA`, y un argumento mal escrito sale con 2. En los dos casos no hubo comparación.

Las versiones de las librerías no forman parte de la salida 2. La imagen fija con `constraints.txt` las de `backend/.venv` (torch 2.15.0, sentence-transformers 6.3.0, transformers 5.24.1, tokenizers 0.23.3, huggingface_hub 2.5.0, numpy 2.4.6, rapidfuzz 3.14.6), y por eso la referencia se genera con ese venv. El script solo imprime la de torch de cada lado; si el venv cambia de versiones, hay que actualizar `constraints.txt`. El CI no usa `constraints.txt`.

`referencia.json` contiene los mensajes del corpus privado de MuadDib: no se commitea, y al terminar se borra la carpeta de la VM.

**Modelo offline con revisión fijada.** El Dockerfile de HF descargaba el modelo sin `revision`, así que guardaba lo que apuntara `main`, mientras `load_model()` pide `MODEL_REVISION` con `HF_HUB_OFFLINE=1`. Funcionaba mientras `main` coincidiera con el SHA fijado. Este Dockerfile descarga `MODEL_REVISION`.

**No verificado en esta sesión:** el build de la imagen en aarch64, `arranque.sh` en una VM real y la capa Caddy del test, porque el entorno donde se escribió no tenía Docker ni Caddy. La primera corrida en la VM es la prueba real.
