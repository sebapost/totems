"""La capa Redis de producción debe tolerar la espera bloqueante de Channels.

channels_redis espera mensajes con BZPOPMIN de `brpop_timeout` segundos. Si la
lectura del socket expira antes o al mismo tiempo, el consumidor cae y la
pantalla se desconecta a cada rato (redis-py 8 fija 5 s por omisión).
"""

from channels_redis.core import RedisChannelLayer
from channels_redis.utils import create_pool, decode_hosts

from config import settings as configuracion


def test_la_lectura_de_redis_espera_mas_que_la_espera_de_channels() -> None:
    capa = configuracion.CHANNEL_LAYERS["default"]
    assert capa["BACKEND"] == "channels_redis.core.RedisChannelLayer"
    for host in decode_hosts(capa["CONFIG"]["hosts"]):
        pool = create_pool(host)
        # La conexión aplica el valor por omisión de redis-py; no se conecta aquí.
        lectura = pool.connection_class(**pool.connection_kwargs).socket_timeout
        assert lectura is None or lectura > RedisChannelLayer.brpop_timeout
