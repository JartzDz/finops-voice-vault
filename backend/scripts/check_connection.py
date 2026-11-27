from app.core.database import supabase


def main():
    response = (
        supabase
        .table("departments")
        .select("*")
        .execute()
    )

    print("Conexion exitosa con Supabase")
    print(f"Departamentos encontrados: {len(response.data)}")
    print("-" * 40)

    for department in response.data:
        name = department["name"]
        budget = department["monthly_budget"]

        print(f"{name}: ${budget:,.2f}")


if __name__ == "__main__":
    main()
