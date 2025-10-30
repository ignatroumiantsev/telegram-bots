import os
import asyncio
from telegram.ext import Application

# Ваш основной код...

async def main():
    # Получаем токен из переменных окружения
    TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN')
    if not TOKEN:
        print("❌ Токен не найден! Установите TELEGRAM_BOT_TOKEN")
        return
    
    application = Application.builder().token(TOKEN).build()
    
    # Ваши обработчики...
    
    print("🤖 Бот запущен на Northflank!")
    
    # Бесконечный цикл с перезапуском при ошибках
    while True:
        try:
            await application.run_polling()
        except Exception as e:
            print(f"❌ Ошибка: {e}")
            print("🔄 Перезапуск через 10 секунд...")
            await asyncio.sleep(10)

if __name__ == '__main__':
    asyncio.run(main())
import logging
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, ConversationHandler
import math

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Состояния разговора
COUNT_TWOS, COUNT_THREES, COUNT_FOURS, COUNT_FIVES, TARGET_GRADE, GRADE_TYPE, ANOTHER_STRATEGY = range(7)

# Хранение временных данных
user_data = {}

def get_grade_type_keyboard(target_grade):
    """Возвращает клавиатуру с вариантами в зависимости от желаемой оценки"""
    target_grade = int(target_grade)
    
    if target_grade == 3:
        keyboard = [
            ["Только тройки", "Только четверки", "Только пятерки"],
            ["Тройки и четверки", "Тройки и пятерки", "Четверки и пятерки"],
            ["Тройки, четверки и пятерки"]
        ]
    elif target_grade == 4:
        keyboard = [
            ["Только четверки", "Только пятерки"],
            ["Четверки и пятерки"]
        ]
    elif target_grade == 5:
        keyboard = [
            ["Только пятерки"]
        ]
    
    return ReplyKeyboardMarkup(
        keyboard,
        one_time_keyboard=True,
        resize_keyboard=True
    )

def get_another_strategy_keyboard():
    """Клавиатура для выбора другой стратегии"""
    keyboard = [
        ["✅ Да, показать другую стратегию"],
        ["❌ Нет, завершить расчет"]
    ]
    return ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True)

def is_average_achieved(current_sum, total_grades, target_average, tolerance=1e-10):
    """Проверяет достигнут ли целевой средний балл с учетом погрешности"""
    if total_grades == 0:
        return False
    current_average = current_sum / total_grades
    return current_average >= target_average - tolerance

def calculate_required_grades(twos, threes, fours, fives, target_grade, grade_type):
    """
    Упрощенный и исправленный расчет нужного количества оценок
    """
    target_average = target_grade - 0.5
    
    # Текущие данные
    total_grades = twos + threes + fours + fives
    current_sum = twos * 2 + threes * 3 + fours * 4 + fives * 5
    
    # Если уже достигли цели (ИСПРАВЛЕНО: используем функцию с допуском)
    if is_average_achieved(current_sum, total_grades, target_average):
        return {"possible": True, "required": 0}
    
    # Для стратегий с одним типом оценок
    if grade_type == "Только тройки":
        grade_value = 3
    elif grade_type == "Только четверки":
        grade_value = 4
    elif grade_type == "Только пятерки":
        grade_value = 5
    else:
        # Для комбинированных стратегий используем упрощенный подход
        return calculate_combined_strategy(twos, threes, fours, fives, target_grade, grade_type)
    
    # Простая математика для одного типа оценок
    # Решаем уравнение: (current_sum + n * grade_value) / (total_grades + n) >= target_average
    # current_sum + n * grade_value >= target_average * (total_grades + n)
    # n * (grade_value - target_average) >= target_average * total_grades - current_sum
    
    numerator = target_average * total_grades - current_sum
    denominator = grade_value - target_average
    
    if denominator <= 0:
        return {"possible": False}
    
    required = max(0, math.ceil(numerator / denominator))
    
    # Проверяем результат с допуском
    new_total = total_grades + required
    new_sum = current_sum + required * grade_value
    
    if is_average_achieved(new_sum, new_total, target_average):
        return {
            "possible": True,
            "required": required,
            "type": get_grade_name(grade_value),
            "new_total": new_total,
            "new_average": new_sum / new_total
        }
    else:
        return {"possible": False}

def calculate_combined_strategy(twos, threes, fours, fives, target_grade, grade_type):
    """Расчет для комбинированных стратегий"""
    target_average = target_grade - 0.5
    total_grades = twos + threes + fours + fives
    current_sum = twos * 2 + threes * 3 + fours * 4 + fives * 5
    
    # Определяем доступные оценки
    allowed_grades = []
    if "тройки" in grade_type:
        allowed_grades.append(3)
    if "четверки" in grade_type:
        allowed_grades.append(4)
    if "пятерки" in grade_type:
        allowed_grades.append(5)
    
    # Пробуем разные количества новых оценок
    for total_new in range(1, 100):
        # Пробуем все возможные комбинации
        for count_3 in range(total_new + 1):
            for count_4 in range(total_new - count_3 + 1):
                count_5 = total_new - count_3 - count_4
                
                # Проверяем соответствие стратегии
                if 3 not in allowed_grades and count_3 > 0:
                    continue
                if 4 not in allowed_grades and count_4 > 0:
                    continue
                if 5 not in allowed_grades and count_5 > 0:
                    continue
                
                new_total = total_grades + total_new
                new_sum = current_sum + (count_3 * 3 + count_4 * 4 + count_5 * 5)
                
                if is_average_achieved(new_sum, new_total, target_average):
                    new_average = new_sum / new_total
                    return {
                        "possible": True,
                        "count_3": count_3,
                        "count_4": count_4,
                        "count_5": count_5,
                        "total_new": total_new,
                        "new_total": new_total,
                        "new_average": new_average
                    }
    
    return {"possible": False}

def get_grade_name(grade_value):
    """Возвращает название оценки во множественном числе"""
    names = {
        3: "троек",
        4: "четверок", 
        5: "пятерок"
    }
    return names.get(grade_value, "оценок")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start"""
    welcome_text = """
🤖 Бот для расчета оценок

Я помогу узнать, сколько оценок нужно получить для достижения желаемой оценки.

Сначала введите количество текущих оценок, затем желаемую оценку и выберите тип оценок для получения.

Используйте /cancel для отмены
"""
    await update.message.reply_text(welcome_text)
    await update.message.reply_text("📝 Введите количество ДВОЕК:")
    return COUNT_TWOS

async def count_twos(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Получаем количество двоек"""
    try:
        twos = int(update.message.text)
        if twos < 0:
            await update.message.reply_text("❌ Количество не может быть отрицательным! Введите снова:")
            return COUNT_TWOS
        
        user_id = update.message.from_user.id
        user_data[user_id] = {'twos': twos}
        await update.message.reply_text("✅ Принято! Теперь введите количество ТРОЕК:")
        return COUNT_THREES
    except ValueError:
        await update.message.reply_text("❌ Введите целое число! Введите количество двоек:")
        return COUNT_TWOS

async def count_threes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Получаем количество троек"""
    try:
        threes = int(update.message.text)
        if threes < 0:
            await update.message.reply_text("❌ Количество не может быть отрицательным! Введите снова:")
            return COUNT_THREES
        
        user_id = update.message.from_user.id
        user_data[user_id]['threes'] = threes
        await update.message.reply_text("✅ Принято! Теперь введите количество ЧЕТВЕРОК:")
        return COUNT_FOURS
    except ValueError:
        await update.message.reply_text("❌ Введите целое число! Введите количество троек:")
        return COUNT_THREES

async def count_fours(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Получаем количество четверок"""
    try:
        fours = int(update.message.text)
        if fours < 0:
            await update.message.reply_text("❌ Количество не может быть отрицательным! Введите снова:")
            return COUNT_FOURS
        
        user_id = update.message.from_user.id
        user_data[user_id]['fours'] = fours
        await update.message.reply_text("✅ Принято! Теперь введите количество ПЯТЕРОК:")
        return COUNT_FIVES
    except ValueError:
        await update.message.reply_text("❌ Введите целое число! Введите количество четверок:")
        return COUNT_FOURS

async def count_fives(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Получаем количество пятерок"""
    try:
        fives = int(update.message.text)
        if fives < 0:
            await update.message.reply_text("❌ Количество не может быть отрицательным! Введите снова:")
            return COUNT_FIVES
        
        user_id = update.message.from_user.id
        user_data[user_id]['fives'] = fives
        await update.message.reply_text("✅ Принято! Теперь введите ЖЕЛАЕМУЮ ОЦЕНКУ (3, 4 или 5):")
        return TARGET_GRADE
    except ValueError:
        await update.message.reply_text("❌ Введите целое число! Введите количество пятерок:")
        return COUNT_FIVES

async def target_grade(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Получаем желаемую оценку"""
    try:
        target_grade = int(update.message.text)
        
        if target_grade not in [3, 4, 5]:
            await update.message.reply_text("❌ Желаемая оценка должна быть 3, 4 или 5! Введите снова:")
            return TARGET_GRADE
        
        user_id = update.message.from_user.id
        user_data[user_id]['target_grade'] = target_grade
        
        keyboard = get_grade_type_keyboard(target_grade)
        
        explanations = {
            3: "✅ Для оценки 3 доступны стратегии с тройками, четверками и пятерками", 
            4: "✅ Для оценки 4 доступны стратегии с четверками и пятерками",
            5: "✅ Для оценки 5 доступна стратегия только с пятерками"
        }
        
        await update.message.reply_text(
            explanations.get(target_grade, "✅ Выберите стратегию:"),
            reply_markup=keyboard
        )
        return GRADE_TYPE
    except ValueError:
        await update.message.reply_text("❌ Введите целое число (3, 4 или 5)! Введите желаемую оценку:")
        return TARGET_GRADE

async def grade_type_selection(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обрабатываем выбор типа оценок и производим расчет"""
    grade_type = update.message.text
    user_id = update.message.from_user.id
    
    if user_id not in user_data:
        await update.message.reply_text("❌ Сессия устарела. Начните заново с /start")
        return ConversationHandler.END
        
    data = user_data[user_id]
    target_grade = data['target_grade']
    
    # Получаем данные и рассчитываем
    twos = data['twos']
    threes = data['threes'] 
    fours = data['fours']
    fives = data['fives']
    
    total_grades = twos + threes + fours + fives
    if total_grades == 0:
        await update.message.reply_text("❌ У вас нет оценок! Начните с /start")
        return ConversationHandler.END
        
    current_sum = twos * 2 + threes * 3 + fours * 4 + fives * 5
    current_average = current_sum / total_grades
    
    result = calculate_required_grades(twos, threes, fours, fives, target_grade, grade_type)
    
    # Сохраняем данные для возможного продолжения
    user_data[user_id]['last_result'] = result
    user_data[user_id]['last_strategy'] = grade_type
    user_data[user_id]['current_average'] = current_average
    
    # Формируем ответ
    response = f"""
📊 Ваши текущие оценки:
• Двоек: {twos}
• Троек: {threes}  
• Четверок: {fours}
• Пятерок: {fives}

📈 Текущий средний балл: {current_average:.2f}
🎯 Желаемая оценка: {target_grade}
📝 Стратегия: {grade_type}
"""
    
    if not result["possible"]:
        response += f"\n❌ Невозможно достичь оценки {target_grade} с выбранной стратегией."
    elif "required" in result and result["required"] == 0:
        response += f"\n🎉 Вы уже достигли желаемой оценки!"
    else:
        if "count_3" in result:
            # Комбинированная стратегия
            details = []
            if result["count_3"] > 0:
                details.append(f"• Троек: {result['count_3']}")
            if result["count_4"] > 0:
                details.append(f"• Четверок: {result['count_4']}") 
            if result["count_5"] > 0:
                details.append(f"• Пятерок: {result['count_5']}")
            
            details_text = "\n".join(details)
            
            response += f"""
✅ Нужно получить:
{details_text}
• Всего новых оценок: {result['total_new']}

📝 После получения:
• Общее количество оценок: {result['new_total']}
• Новый средний балл: {result['new_average']:.2f}
"""
        else:
            # Простая стратегия
            response += f"""
✅ Нужно получить еще {result['required']} {result['type']}

📝 После получения:
• Общее количество оценок: {result['new_total']}
• Новый средний балл: {result['new_average']:.2f}
"""
    
    await update.message.reply_text(response, reply_markup=ReplyKeyboardRemove())
    
    # НОВОЕ: Предлагаем другую стратегию только для оценок 3 и 4
    if target_grade in [3, 4]:
        await update.message.reply_text(
            "🔄 Хотите посмотреть расчет для другой стратегии?",
            reply_markup=get_another_strategy_keyboard()
        )
        return ANOTHER_STRATEGY
    else:
        # ДОБАВЛЕНО: Финальное сообщение для оценки 5
        final_message = """
🎓 Финальный расчет для оценки 5 завершен!

💡 Для оценки 5 доступна только стратегия с пятерками, 
так как только пятерки гарантируют результат без риска.

Если хотите посчитать для других целей - используйте /start
        """
        await update.message.reply_text(final_message)
        
        if user_id in user_data:
            del user_data[user_id]
        return ConversationHandler.END

async def another_strategy(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик выбора другой стратегии"""
    user_id = update.message.from_user.id
    choice = update.message.text
    
    if choice == "❌ Нет, завершить расчет":
        await update.message.reply_text(
            "✅ Расчет завершен! Если нужно посчитать снова - используйте /start",
            reply_markup=ReplyKeyboardRemove()
        )
        if user_id in user_data:
            del user_data[user_id]
        return ConversationHandler.END
    
    elif choice == "✅ Да, показать другую стратегию":
        # Возвращаем к выбору стратегии
        data = user_data[user_id]
        target_grade = data['target_grade']
        
        keyboard = get_grade_type_keyboard(target_grade)
        
        await update.message.reply_text(
            "🔄 Выберите другую стратегию для расчета:",
            reply_markup=keyboard
        )
        return GRADE_TYPE
    
    else:
        await update.message.reply_text(
            "Пожалуйста, выберите один из предложенных вариантов:",
            reply_markup=get_another_strategy_keyboard()
        )
        return ANOTHER_STRATEGY

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отмена разговора"""
    user_id = update.message.from_user.id
    if user_id in user_data:
        del user_data[user_id]
    
    await update.message.reply_text("❌ Операция отменена.", reply_markup=ReplyKeyboardRemove())
    return ConversationHandler.END

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /help"""
    help_text = """
📋 Как пользоваться ботом:

1. /start - начать расчет
2. Ввести текущие оценки (2, 3, 4, 5)
3. Выбрать желаемую оценку (3, 4, 5)  
4. Выбрать стратегию из предложенных
5. После расчета можно посмотреть другие стратегии

ℹ️ Формула: желаемый средний балл = желаемая оценка - 0.5

Доступные желаемые оценки:
• 3 - тройка
• 4 - четверка  
• 5 - пятерка
"""
    await update.message.reply_text(help_text)

def main():
    TOKEN = "8251702955:AAE-Q5LhpwM7AOln75W1wMjy22RGm00_N70"
    application = Application.builder().token(TOKEN).build()
    
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler('start', start)],
        states={
            COUNT_TWOS: [MessageHandler(filters.TEXT & ~filters.COMMAND, count_twos)],
            COUNT_THREES: [MessageHandler(filters.TEXT & ~filters.COMMAND, count_threes)],
            COUNT_FOURS: [MessageHandler(filters.TEXT & ~filters.COMMAND, count_fours)],
            COUNT_FIVES: [MessageHandler(filters.TEXT & ~filters.COMMAND, count_fives)],
            TARGET_GRADE: [MessageHandler(filters.TEXT & ~filters.COMMAND, target_grade)],
            GRADE_TYPE: [MessageHandler(filters.TEXT & ~filters.COMMAND, grade_type_selection)],
            ANOTHER_STRATEGY: [MessageHandler(filters.TEXT & ~filters.COMMAND, another_strategy)],
        },
        fallbacks=[CommandHandler('cancel', cancel)]
    )
    
    application.add_handler(conv_handler)
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("cancel", cancel))
    
    print("Бот запущен...")
    application.run_polling()

if __name__ == '__main__':
    main()