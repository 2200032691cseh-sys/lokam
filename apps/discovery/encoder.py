def load_encoder(model_dir):
    import numpy as np
    import onnxruntime
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(model_dir / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=128)
    tokenizer.enable_padding()
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    options.graph_optimization_level = (
        onnxruntime.GraphOptimizationLevel.ORT_ENABLE_BASIC
    )
    options.enable_cpu_mem_arena = False
    options.enable_mem_pattern = False
    session = onnxruntime.InferenceSession(
        str(model_dir / "model.onnx"),
        sess_options=options,
        providers=["CPUExecutionProvider"],
    )
    required = {value.name for value in session.get_inputs()}

    def encode(texts):
        encoded = tokenizer.encode_batch(texts)
        values = {
            "input_ids": np.asarray([entry.ids for entry in encoded], dtype=np.int64),
            "attention_mask": np.asarray(
                [entry.attention_mask for entry in encoded], dtype=np.int64
            ),
            "token_type_ids": np.asarray(
                [entry.type_ids for entry in encoded], dtype=np.int64
            ),
        }
        states = session.run(
            ["last_hidden_state"], {name: values[name] for name in required}
        )[0]
        mask = values["attention_mask"][..., None]
        pooled = (states * mask).sum(axis=1) / mask.sum(axis=1)
        normalized = pooled / np.linalg.norm(pooled, axis=1, keepdims=True)
        if normalized.shape[1] != 384 or not np.isfinite(normalized).all():
            raise ValueError("Unexpected or non-finite E5 embeddings.")
        return normalized

    def encode_passage(text):
        return encode([text])[0].tolist()

    return encode_passage
