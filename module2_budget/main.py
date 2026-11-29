from src.budget import (
    create_category, display_categories, set_monthly_budget,
    calculate_remaining_budget, check_overspending,
)


def run_cli():
    categories, budgets = [], {}
    while True:
        print("\n=== Smart Expense Tracker (Mod 2: Budgets) ===")
        print("1. Create Category\n2. View Categories\n3. Set Monthly Budget")
        print("4. Calculate Remaining Budget\n5. Check Overspending\n6. Exit")
        choice = input("\nSelect an option (1-6): ").strip()

        if choice == "1":
            create_category(categories, input("Category name: "))
        elif choice == "2":
            display_categories(categories)
        elif choice == "3":
            set_monthly_budget(budgets, input("Category name: "), input("Budget amount: "))
        elif choice == "4":
            calculate_remaining_budget(input("Budget: "), input("Amount spent: "))
        elif choice == "5":
            expenses = {}
            for cat in budgets:
                value = input(f"Amount spent on {cat} (blank = 0): ").strip() or "0"
                expenses[cat] = value
            check_overspending(budgets, expenses)
        elif choice == "6":
            print("Exiting. Goodbye!")
            break
        else:
            print("Invalid choice. Please enter a number from 1 to 6.")


if __name__ == "__main__":
    run_cli()
