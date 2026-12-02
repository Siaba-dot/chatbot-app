"""RVM modelio imitacija testams (be tikro modelio): „žmogus“ – elipsė kadro viduryje."""
import numpy as np


class FakeMatting:
    """Tie patys įėjimai ir išėjimai kaip RVM: pha = 1 elipsėje viduryje, 0 – aplink."""
    _cache = {}

    def run(self, _names, feed):
        x = feed["src"]
        _, _, h, w = x.shape
        if (h, w) not in self._cache:
            yy, xx = np.mgrid[0:h, 0:w]
            pha = (((xx - w / 2) / (w * 0.3)) ** 2 + ((yy - h / 2) / (h * 0.3)) ** 2 < 1).astype(np.float32)
            self._cache[(h, w)] = pha[None, None]
        z = np.zeros((1, 1, 1, 1), np.float32)
        return [x, self._cache[(h, w)], z, z, z, z]
