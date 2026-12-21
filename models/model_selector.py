from main import MODEL_NAME

def choose_model(available_models: list[str]) -> str:
    if not available_models:
        return MODEL_NAME

    # Acepta el nombre exacto configurado o la variante sin etiqueta :latest.
    if MODEL_NAME in available_models:
        return MODEL_NAME
    if f"{MODEL_NAME}:latest" in available_models:
        return f"{MODEL_NAME}:latest"

    print(f"\nEl modelo configurado ({MODEL_NAME}) no aparece en la lista local.")
    print("Puedes elegir uno de los modelos instalados:")
    for index, name in enumerate(available_models, start=1):
        print(f"  {index}. {name}")
    print("  0. Escribir otro nombre (debe estar instalado localmente)")

    while True:
        choice = input("Modelo [1]: ").strip() or "1"
        if choice.isdigit():
            number = int(choice)
            if number == 0:
                typed = input("Nombre del modelo: ").strip()
                return typed or MODEL_NAME
            if 1 <= number <= len(available_models):
                return available_models[number - 1]
        print("Selección no válida.")
