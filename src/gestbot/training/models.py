"""Les trois architectures imposées (cahier des charges §4).

A  régression logistique  42 → 7           301 paramètres, 294 MAC
B  MLP compact            42 → 8 → 7       407 paramètres, 392 MAC
C  MLP profond            42 → 16 → 8 → 7  887 paramètres, 856 MAC

Les sorties sont des logits (softmax uniquement dans la perte) : c'est ce que
calcule le firmware int8 avant sa table softmax.
"""
from __future__ import annotations

ARCHITECTURES = {
    "A_logreg": [],
    "B_mlp8": [8],
    "C_mlp16_8": [16, 8],
}
EXPECTED = {  # (paramètres, MAC) du cahier des charges
    "A_logreg": (301, 294),
    "B_mlp8": (407, 392),
    "C_mlp16_8": (887, 856),
}


def layer_dims(arch: str, n_in: int = 42, n_out: int = 7) -> list[tuple[int, int]]:
    dims = [n_in] + ARCHITECTURES[arch] + [n_out]
    return list(zip(dims[:-1], dims[1:]))


def count_params_macs(arch: str) -> tuple[int, int]:
    d = layer_dims(arch)
    return sum(i * o + o for i, o in d), sum(i * o for i, o in d)


def build_model(arch: str, l2: float = 0.0, seed: int = 42):
    import keras
    from keras import layers, regularizers

    reg = regularizers.l2(l2) if l2 > 0 else None
    init = keras.initializers.GlorotUniform(seed=seed)
    inp = keras.Input(shape=(42,), name="features")
    x = inp
    for k, units in enumerate(ARCHITECTURES[arch]):
        x = layers.Dense(units, activation="relu", kernel_regularizer=reg, kernel_initializer=init,
                         name=f"dense_{k}")(x)
    out = layers.Dense(7, kernel_regularizer=reg, kernel_initializer=init, name="logits")(x)
    return keras.Model(inp, out, name=arch)


def dense_weights(model) -> list[tuple]:
    """[(W (in,out) float32, b (out,), relu: bool)] dans l'ordre d'exécution."""
    out = []
    dense = [layer for layer in model.layers if layer.__class__.__name__ == "Dense"]
    for k, layer in enumerate(dense):
        W, b = layer.get_weights()
        out.append((W.astype("float32"), b.astype("float32"), k < len(dense) - 1))
    return out
