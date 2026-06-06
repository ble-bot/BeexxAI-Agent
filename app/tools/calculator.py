from simpleeval import simple_eval
from langchain.tools import tool
import math

@tool
def calculator(expression: str) -> str:
    """
    Realiza cálculos matemáticos profesionales. 
    Soporta operaciones básicas (+, -, *, /), potencias (**), paréntesis y constantes matemáticas.
    Ejemplo: "(2 + 2) * 5", "sqrt(16)", "pow(2, 3)".
    """
    try:
        # Definir funciones permitidas para mayor seguridad
        functions = {
            "sqrt": math.sqrt,
            "sin": math.sin,
            "cos": math.cos,
            "tan": math.tan,
            "pow": pow,
            "abs": abs,
            "log": math.log
        }
        # Evaluar la expresión de forma segura
        result = simple_eval(expression, functions=functions)
        return f"Resultado: {result}"
    except Exception as e:
        return f"Error en el cálculo: {str(e)}"
