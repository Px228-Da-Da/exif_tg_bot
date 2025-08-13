import asyncio
import os
from aiogram import Bot, Dispatcher, F, types
from aiogram.types import Message, FSInputFile
from aiogram.enums import ParseMode
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from dotenv import load_dotenv
import aiofiles
import subprocess
import zipfile
import time
import json
import random
from keyboards import settings_keyboard, profile_selection_keyboard, PROFILES
from utils import modify_image, apply_exif_metadata, get_phash, generate_random_filename, clean_tmp
from keyboards import settings_keyboard, profile_selection_keyboard
import shutil
from datetime import datetime, timedelta

import logging
from pathlib import Path

# Налаштування логування
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("bot.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)



# --- Загрузка .env
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
TMP_DIR = os.getenv("TMP_DIR", "tmp/")

from utils import PROFILES, get_random_profile
import random

# Используем случайный профиль по умолчанию
pro_files_json = get_random_profile()

# --- FSM: состояние ожидания изображений
class Form(StatesGroup):
    collecting_photos = State()
    setting_options = State()

# --- Бот
from aiogram.client.default import DefaultBotProperties

bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)
dp = Dispatcher(storage=MemoryStorage())


from keyboards import settings_keyboard

from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

def main_menu_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⚙️ Настройки", callback_data="open_settings")]
    ])


@dp.message(F.text == "/start")
async def start_handler(message: Message, state: FSMContext):
    await state.clear()
    await state.set_state(Form.collecting_photos)
    logger.info(f"User {message.from_user.id} started session")
    
    welcome_msg = await message.answer(
        "👋 Добро пожаловать! Можешь сразу отправить фото или изменить настройки.",
        reply_markup=main_menu_keyboard()
    )
    
    await state.update_data(
        photos=[],
        gps=True,
        profile=pro_files_json,
        strength=2,
        filename_fmt="IMG_XXXXX.JPG",
        exif_mode="random",
        welcome_message_id=welcome_msg.message_id
    )

@dp.callback_query(F.data == "open_settings")
async def open_settings(callback: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    await callback.message.edit_text(
        "⚙️ Текущие настройки:",
        reply_markup=settings_keyboard(
            gps=data.get("gps", True),
            profile=data.get("profile", pro_files_json),
            strength=data.get("strength", 2),
            filename_fmt=data.get("filename_fmt", "IMG_XXXXX.JPG"),
            exif_mode=data.get("exif_mode", "random")  # Передаємо поточний стан
        )
    )
    await callback.answer()

@dp.callback_query(F.data == "process_photos")
async def process_photos_callback(callback: types.CallbackQuery, state: FSMContext):
    try:
        # Удаляем сообщение с кнопкой "Готово"
        await callback.message.delete()
        
        # Отправляем новое сообщение о начале обработки
        processing_msg = await callback.message.answer("🔄 Обрабатываю 1/1...")
        
        # Вызываем обработку фото через create_task
        asyncio.create_task(process_photos_task(callback.message, state, processing_msg))
        
        # Отвечаем на callback, чтобы убрать "часики" у кнопки
        await callback.answer()
    except Exception as e:
        print(f"Error in process_photos_callback: {e}")

async def process_photos_task(message: Message, state: FSMContext, processing_msg: Message):
    try:
        data = await state.get_data()
        custom_exif = data.get("custom_exif")
        
        if custom_exif:
            logger.info(f"Using custom EXIF: {json.dumps(custom_exif, indent=2)}")
        custom_exif = data.get("custom_exif") if data.get("exif_mode") == "manual" else None
        photos = data.get("photos", [])
        if not photos:
            await processing_msg.edit_text("❗Нет фото для обработки")
            return

        logger.info(f"Starting processing {len(photos)} photos")

        processed_paths = []
        total_photos = len(photos)
        last_update = 0
        last_text = ""

        # 🔸 Получаем один профиль на весь архив
        exif_mode = data.get("exif_mode", "random")
        if exif_mode == "random":
            profile_name = get_random_profile()
        else:
            profile_name = data.get("profile", get_random_profile())

        if not profile_name:
            await processing_msg.edit_text("❌ Нет доступных EXIF-профилей")
            return

        # 🔸 Генерируем фиксированную дату и GPS для всего архива
        now = datetime.now() + timedelta(
            days=random.randint(-30, 30),
            hours=random.randint(0, 23),
            minutes=random.randint(0, 59),
            seconds=random.randint(0, 59)
        )
        fixed_datetime = now.strftime("%Y:%m:%d %H:%M:%S")

        if data.get("gps", True):
            base_lat, base_lon = 48.45, 34.98
            lat = base_lat + random.uniform(-1.0, 1.0)
            lon = base_lon + random.uniform(-1.0, 1.0)
            fixed_gps = {
                "lat": lat,
                "lon": lon,
                "alt": random.uniform(0, 500),
                "dir": random.uniform(0, 360),
                "dop": random.uniform(1.0, 5.0)
            }
        else:
            fixed_gps = None


        for idx, path in enumerate(photos, 1):
            try:
                current_time = time.time()
                current_text = f"🔄 Обрабатываю {idx}/{total_photos}..."

                if (current_time - last_update > 0.5 or current_text != last_text or idx == 1):
                    if processing_msg.text != current_text:
                        await processing_msg.edit_text(current_text)
                        last_update = current_time
                        last_text = current_text

                if not os.path.exists(path):
                    print(f"Source file {path} not found, skipping")
                    continue

                # Модифицируем изображение
                out_path = modify_image(path, strength=data.get("strength", 2))

                # Применяем EXIF (один профиль на весь архив)
                success = apply_exif_metadata(
                    out_path,
                    profile_name=profile_name if not custom_exif else None,
                    gps_on=data.get("gps", True),
                    fixed_datetime=fixed_datetime,
                    fixed_gps=fixed_gps,
                    custom_exif_data=custom_exif
                )


                if not success:
                    print(f"Failed to apply EXIF to {out_path}")
                    continue

                # Генерация имени
                filename_fmt = data.get("filename_fmt", "IMG_XXXXX.JPG")
                if "XXXXX" in filename_fmt:
                    new_name = filename_fmt.replace("XXXXX", str(random.randint(10000, 99999)))
                elif "#####" in filename_fmt:
                    new_name = filename_fmt.replace("#####", str(idx).zfill(5))
                else:
                    new_name = f"photo_{idx}.jpg"

                final_path = os.path.join(TMP_DIR, new_name)

                if os.path.exists(out_path):
                    if os.path.exists(final_path):
                        os.remove(final_path)
                    shutil.move(out_path, final_path)
                    processed_paths.append(final_path)
                else:
                    print(f"Processed file {out_path} not found")

            except Exception as e:
                print(f"Error processing photo {idx}: {e}")
                continue

        if not processed_paths:
            await processing_msg.edit_text("❌ Не удалось обработать ни одного фото")
            return

        # Создание ZIP-архива
        zip_path = os.path.join(TMP_DIR, "result.zip")
        try:
            with zipfile.ZipFile(zip_path, "w") as zipf:
                for file_path in processed_paths:
                    arcname = os.path.basename(file_path)
                    zipf.write(file_path, arcname)
        except Exception as e:
            print(f"Error creating ZIP: {e}")
            await processing_msg.edit_text("⚠️ Ошибка при создании архива")
            return

        await processing_msg.edit_text("✅ Обработка завершена", reply_markup=main_menu_keyboard())

        await message.answer_document(
            FSInputFile(zip_path, filename="photos.zip"),
            caption="✅ Обработка завершена"
        )
        # Показать главное меню после завершения
        await message.answer("🏠 Главное меню", reply_markup=main_menu_keyboard())

    except Exception as e:
        print(f"Error in process_photos_task: {e}")
        await processing_msg.edit_text("⚠️ Произошла ошибка при обработке")
    finally:
        clean_tmp()
        await state.clear()


def clean_tmp():
    """Удаляет все временные файлы"""
    try:
        shutil.rmtree(TMP_DIR, ignore_errors=True)
        os.makedirs(TMP_DIR, exist_ok=True)
        logger.info("Temporary directory cleaned successfully")
        return True
    except Exception as e:
        logger.error(f"Failed to clean temp directory: {e}")
        return False

@dp.callback_query(F.data == "open_exif_mode_menu")
async def open_exif_mode_menu(callback: types.CallbackQuery, state: FSMContext):
    try:
        await callback.message.edit_text(
            "📷 Выберите режим EXIF:",
            reply_markup=exif_mode_keyboard()
        )
    except Exception as e:
        print(f"Error opening EXIF menu: {e}")
    await callback.answer()

def exif_mode_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎲 Random EXIF (ON)", callback_data="set_exif_mode_random")],
        [InlineKeyboardButton(text="✏️ Ввести EXIF вручную", callback_data="enter_exif_manually")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_settings")]
    ])

@dp.callback_query(F.data == "set_exif_mode_random")
async def set_exif_mode_random(callback: types.CallbackQuery, state: FSMContext):
    await state.update_data(exif_mode="random")
    data = await state.get_data()
    await callback.message.edit_text(
        "⚙️ Текущие настройки:",
        reply_markup=settings_keyboard(
            gps=data.get("gps", True),
            profile=data.get("profile", pro_files_json),
            strength=data.get("strength", 2),
            filename_fmt=data.get("filename_fmt", "IMG_XXXXX.JPG"),
            exif_mode="random"  # Вказуємо активний режим
        )
    )
    await callback.answer("Режим EXIF: случайные данные")

@dp.callback_query(F.data == "enter_exif_manually")
async def enter_exif_manually(callback: types.CallbackQuery, state: FSMContext):
    await state.update_data(exif_mode="manual")
    data = await state.get_data()
    await callback.message.edit_text(
        "✏️ Введите EXIF данные в формате JSON:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Назад", callback_data="open_exif_mode_menu")]
        ])
    )
    await callback.answer()

# bot.py (исправленные обработчики)
async def safe_delete_message(chat_id: int, message_id: int):
    try:
        await bot.delete_message(chat_id=chat_id, message_id=message_id)
    except Exception as e:
        print(f"Не удалось удалить сообщение: {e}")

@dp.callback_query(F.data == "back_to_main")
async def back_to_main(callback: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    if "welcome_message_id" in data:
        await safe_delete_message(callback.message.chat.id, data["welcome_message_id"])

    welcome_msg = await callback.message.answer(
        "👋 Добро пожаловать! Можешь сразу отправить фото или изменить настройки.",
        reply_markup=main_menu_keyboard()
    )
    await state.update_data(welcome_message_id=welcome_msg.message_id)
    
    await safe_delete_message(callback.message.chat.id, callback.message.message_id)

@dp.callback_query(F.data == "toggle_gps")
async def toggle_gps(callback: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    gps = not data.get("gps", True)
    await state.update_data(gps=gps)
    
    # Get current message text and markup
    current_text = callback.message.text
    current_markup = callback.message.reply_markup
    
    # Generate new markup
    new_markup = settings_keyboard(
        gps=gps,
        profile=data.get("profile", pro_files_json),
        strength=data.get("strength", 2),
        filename_fmt=data.get("filename_fmt", "IMG_XXXXX.JPG"),
        exif_mode=data.get("exif_mode", "random")
    )
    
    # Only edit if something actually changed
    if str(current_markup) != str(new_markup):
        try:
            await callback.message.edit_reply_markup(reply_markup=new_markup)
        except Exception as e:
            print(f"Error updating markup: {e}")
    
    await callback.answer(f"GPS: {'ON' if gps else 'OFF'}")


@dp.callback_query(F.data == "change_profile")
async def change_profile(callback: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    current_profile = data.get("profile", get_random_profile())
    await callback.message.edit_text(
        "📷 Выберите профиль EXIF:",
        reply_markup=profile_selection_keyboard(current_profile)
    )
    await callback.answer()

@dp.callback_query(F.data.startswith("select_profile_"))
async def select_profile(callback: types.CallbackQuery, state: FSMContext):
    selected_profile_name = callback.data.replace("select_profile_", "")
    
    if selected_profile_name == "random":
        selected_profile_name = get_random_profile()
        if not selected_profile_name:
            await callback.answer("Нет доступных профилей")
            return
    
    await state.update_data(profile=selected_profile_name)
    
    data = await state.get_data()
    # Отображаем имя профиля без расширения .json
    display_name = selected_profile_name.replace('.json', '')
    keyboard = settings_keyboard(
        gps=data.get("gps", True),
        profile=display_name,
        strength=data.get("strength", 2),
        filename_fmt=data.get("filename_fmt", "IMG_XXXXX.JPG")
    )
    
    await callback.message.edit_text("⚙️ Текущие настройки:", reply_markup=keyboard)
    await callback.answer(f"Выбран профиль: {display_name}")

@dp.callback_query(F.data == "back_to_settings")
async def back_to_settings(callback: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    await callback.message.edit_text(
        "⚙️ Текущие настройки:",
        reply_markup=settings_keyboard(
            gps=data.get("gps", True),
            profile=data.get("profile", pro_files_json),
            strength=data.get("strength", 2),
            filename_fmt=data.get("filename_fmt", "IMG_XXXXX.JPG")
        )
    )
    await callback.answer()

@dp.callback_query(F.data == "change_strength")
async def change_strength(callback: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    current = data.get("strength", 2)
    new = {2: 4, 4: 6, 6: 2}[current]
    
    await state.update_data(strength=new)
    
    # Get current message text and markup
    current_markup = callback.message.reply_markup
    
    # Generate new markup
    new_markup = settings_keyboard(
        gps=data.get("gps", True),
        profile=data.get("profile", pro_files_json),
        strength=new,
        filename_fmt=data.get("filename_fmt", "IMG_XXXXX.JPG"),
        exif_mode=data.get("exif_mode", "random")
    )
    
    # Only edit if something actually changed
    if str(current_markup) != str(new_markup):
        try:
            await callback.message.edit_reply_markup(reply_markup=new_markup)
        except Exception as e:
            print(f"Error updating markup: {e}")
    
    await callback.answer(f"Уникализация: {new}")

@dp.callback_query(F.data == "change_filename")
async def change_filename(callback: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    current = data.get("filename_fmt", "IMG_XXXXX.JPG")
    new = "photo_#####.jpg" if current == "IMG_XXXXX.JPG" else "IMG_XXXXX.JPG"
    
    await state.update_data(filename_fmt=new)
    keyboard = settings_keyboard(
        gps=data.get("gps", True),
        profile=data.get("profile", "iPhone").split('.')[0],
        strength=data.get("strength", 2),
        filename_fmt=new
    )
    try:
        await callback.message.edit_reply_markup(reply_markup=keyboard)
    except:
        pass  # Ignore "not modified" errors
    await callback.answer(f"Имя: {new}")


# Додамо ці константи на початку файлу
# ADMIN_IDS = os.getenv("ADMIN_IDS")  # Замініть на ваш ID
ADMIN_IDS = list(map(int, os.getenv("ADMIN_IDS", "").split(","))) if os.getenv("ADMIN_IDS") else []

DEFAULT_MAX_FILES = os.getenv("MAX_FILES")

# Додамо цей обробник після інших обробників
@dp.message(F.text == "/admin")
async def admin_panel(message: Message, state: FSMContext):
    if not ADMIN_IDS:  # Якщо список адмінів порожній
        await message.answer("⚠️ Адмін-панель вимкнена (не вказано ADMIN_IDS)")
        return
        
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ Доступ заборонено")
        return

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📋 Переглянути логи", callback_data="view_logs")],
        [InlineKeyboardButton(text="🧹 Очистити тимчасові файли", callback_data="clean_temp")],
        [InlineKeyboardButton(text="🔢 Змінити ліміт файлів", callback_data="change_file_limit")],
        [InlineKeyboardButton(text="🔙 На головну", callback_data="back_to_main")]
    ])
    
    await message.answer("🛠️ Адмін-панель:", reply_markup=keyboard)

@dp.callback_query(F.data == "view_logs")
async def view_logs(callback: types.CallbackQuery):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("⛔ Доступ заборонено")
        return

    log_file = Path("bot.log")
    if not log_file.exists():
        await callback.message.answer("📜 Логи відсутні")
        return

    try:
        await callback.message.answer_document(
            FSInputFile("bot.log", filename="bot_logs.txt"),
            caption="📜 Останні логи бота"
        )
    except Exception as e:
        logger.error(f"Failed to send logs: {e}")
        await callback.message.answer("❌ Не вдалося відправити логи")

@dp.callback_query(F.data == "clean_temp")
async def clean_temp_files(callback: types.CallbackQuery):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("⛔ Доступ заборонено")
        return

    try:
        # clean_tmp()
        logger.info("Temp files cleaned by admin")
        await callback.message.answer("✅ Тимчасові файли очищено")
    except Exception as e:
        logger.error(f"Failed to clean temp: {e}")
        await callback.message.answer("❌ Не вдалося очистити тимчасові файли")

class AdminStates(StatesGroup):
    waiting_for_new_limit = State()

@dp.callback_query(F.data == "change_file_limit")
async def request_new_limit(callback: types.CallbackQuery, state: FSMContext):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("⛔ Доступ заборонено")
        return

    await callback.message.answer(
        "Введіть новий ліміт файлів (1-50):",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Скасувати", callback_data="back_to_admin")]
            ])
        )

    await state.set_state(AdminStates.waiting_for_new_limit)

@dp.message(AdminStates.waiting_for_new_limit)
async def process_new_limit(message: Message, state: FSMContext):
    try:
        new_limit = int(message.text)
        if 1 <= new_limit <= 50:
            os.environ["MAX_FILES"] = str(new_limit)
            logger.info(f"Admin changed MAX_FILES to {new_limit}")
            await message.answer(f"✅ Ліміт файлів змінено на {new_limit}")
        else:
            await message.answer("❌ Ліміт повинен бути від 1 до 50")
    except ValueError:
        await message.answer("❌ Будь ласка, введіть число")

    await state.clear()
    await admin_panel(message, state)

@dp.callback_query(F.data == "back_to_admin")
async def back_to_admin(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await admin_panel(callback.message, state)

@dp.message(F.text == "/done")
async def handle_done(message: Message, state: FSMContext):
    try:
        data = await state.get_data()
        photos = data.get("photos", [])
        
        if not photos:
            await message.answer("❗Ты ещё не отправил ни одного фото.")
            return

        processing_msg = await message.answer("⚙️ Початок обробки...")
        
        # Обробка фото
        processed_paths = []
        for idx, path in enumerate(photos, 1):
            try:
                await processing_msg.edit_text(f"🔄 Обрабатываю {idx}/{len(photos)}...")
                
                out_path = modify_image(path, strength=data.get("strength", 2))
                success = apply_exif_metadata(
                    out_path,
                    profile_name=profile_name,
                    gps_on=data.get("gps", True),
                    fixed_datetime=fixed_datetime,
                    fixed_gps=fixed_gps
                )

                
                if not success:
                    continue
                
                # Генерація унікального імені файлу
                new_name = generate_output_filename(data.get("filename_fmt", "IMG_XXXXX.JPG"), idx)
                final_path = os.path.join(TMP_DIR, new_name)
                os.rename(out_path, final_path)
                processed_paths.append(final_path)
                
            except Exception as e:
                print(f"Error processing photo {idx}: {e}")
                continue

        if not processed_paths:
            await processing_msg.edit_text("❌ Не удалось обработать ни одного фото")
            return

        # Створення ZIP
        zip_path = os.path.join(TMP_DIR, "result.zip")
        with zipfile.ZipFile(zip_path, "w") as zipf:
            for file_path in processed_paths:
                zipf.write(file_path, os.path.basename(file_path))

        # Відправка результату
        await message.answer_document(
            FSInputFile(zip_path, filename="photos.zip"),
            caption="✅ Обробка завершена"
        )
        await message.answer("🏠 Головне меню", reply_markup=main_menu_keyboard())
        
    except Exception as e:
        print(f"Error in handle_done: {e}")
        await message.answer("⚠️ Сталася помилка під час обробки")
    finally:
        # clean_tmp()
        await state.clear()

def generate_output_filename(fmt, index):
    if "XXXXX" in fmt:
        return fmt.replace("XXXXX", str(random.randint(10000, 99999)))
    elif "#####" in fmt:
        return fmt.replace("#####", str(index).zfill(5))
    return f"photo_{index}.jpg"

def validate_exif(image_path):
    """Проверяет корректность EXIF-данных в обработанном файле"""
    try:
        cmd = ["exiftool", "-j", image_path]
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        
        if result.returncode != 0:
            return False, f"Ошибка чтения EXIF: {result.stderr.decode()}"
        
        exif_data = json.loads(result.stdout.decode())[0]
        
        # Обов'язкові поля (тепер GPS не обов'язкові)
        required_fields = ['Make', 'Model', 'DateTimeOriginal', 'ImageUniqueID']
        
        missing_fields = [field for field in required_fields if field not in exif_data]
        if missing_fields:
            return False, f"Отсутствуют обязательные поля: {', '.join(missing_fields)}"
        
        return True, "EXIF данные валидны"
    except Exception as e:
        return False, f"Ошибка валидации: {str(e)}"


@dp.message(F.photo)
async def handle_each_photo(message: Message, state: FSMContext):
    # Проверяем, находится ли пользователь в состоянии collecting_photos
    current_state = await state.get_state()
    if current_state != Form.collecting_photos.state:
        await state.set_state(Form.collecting_photos)
        await state.update_data(
            photos=[],
            gps=True,
            profile=pro_files_json,
            strength=2,
            filename_fmt="IMG_XXXXX.JPG",
            exif_mode="random",
            welcome_message_id=None
        )

    data = await state.get_data()
    photos = data.get("photos", [])
    
    max_files = int(os.getenv("MAX_FILES", 10))
    if len(photos) >= max_files:
        await message.answer(f"🚫 Достигнуто максимальное количество файлов ({max_files}).")
        return

    photo = message.photo[-1]
    file_info = await bot.get_file(photo.file_id)
    
    try:
        input_path = generate_random_filename(ext=".jpg")
        await bot.download_file(file_info.file_path, destination=input_path)
        
        if not os.path.exists(input_path):
            raise Exception("Файл не был создан")
            
        photos.append(input_path)
        await state.update_data(photos=photos)
        
        # Удаление предыдущего сообщения (если есть)
        if "welcome_message_id" in data and data["welcome_message_id"]:
            try:
                await bot.delete_message(chat_id=message.chat.id, message_id=data["welcome_message_id"])
            except:
                pass

        # Отправка нового сообщения с кнопкой "Готово"
        done_keyboard = InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="✅ Готово", callback_data="process_photos")]]
        )
        new_message = await message.answer(
            f"✅ Принято {len(photos)} фото. Нажми кнопку, когда всё готово:",
            reply_markup=done_keyboard
        )
        await state.update_data(welcome_message_id=new_message.message_id)
        
    except Exception as e:
        logger.error(f"Error handling photo: {e}")
        await message.answer("⚠️ Не удалось обработать фото. Попробуйте еще раз.")


@dp.message(F.document)
async def handle_json_file(message: Message, state: FSMContext):
    if not message.document.file_name.lower().endswith('.json'):
        return

    try:
        # Скачиваем файл
        file_info = await bot.get_file(message.document.file_id)
        json_path = os.path.join(TMP_DIR, f"custom_exif_{message.from_user.id}.json")
        await bot.download_file(file_info.file_path, destination=json_path)

        # Проверяем и загружаем JSON
        with open(json_path, 'r', encoding='utf-8') as f:
            exif_data = json.load(f)
        
        # Базовая валидация
        if not isinstance(exif_data, dict):
            await message.answer("❌ JSON должен содержать объект с тегами")
            return

        # Сохраняем в состояние
        await state.update_data(
            exif_mode="manual",
            custom_exif=exif_data,
            profile="custom.json"
        )

        # Формируем информацию о профиле
        profile_info = [
            f"📷 Устройство: {exif_data.get('Make', '?')} {exif_data.get('Model', '?')}",
            f"📅 Дата: {exif_data.get('DateTimeOriginal', 'не указана')}",
            f"🔍 Параметры: F/{exif_data.get('FNumber', '?')} ISO {exif_data.get('ISO', '?')}"
        ]

        await message.answer(
            "✅ Кастомный EXIF профиль успешно загружен!\n" + "\n".join(profile_info),
            reply_markup=settings_keyboard(
                gps="GPSLatitude" in exif_data,  # Автоматически определяем наличие GPS
                profile="custom.json",
                strength=(await state.get_data()).get("strength", 2),
                filename_fmt=(await state.get_data()).get("filename_fmt", "IMG_XXXXX.JPG"),
                exif_mode="manual"
            )
        )

    except json.JSONDecodeError:
        await message.answer("❌ Ошибка: файл не является валидным JSON")
    except Exception as e:
        logger.error(f"JSON processing error: {e}")
        await message.answer("❌ Ошибка при обработке EXIF данных")


async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())


@dp.message(F.text)
async def handle_manual_exif_text(message: Message, state: FSMContext):
    # Accept JSON pasted as plain text when user is in manual mode
    try:
        data = await state.get_data()
        if data.get("exif_mode") != "manual":
            return  # ignore plain text unless manual mode is active

        text = message.text.strip()
        if not (text.startswith("{") and text.endswith("}")):
            return

        exif_data = json.loads(text)
        if not isinstance(exif_data, dict):
            await message.answer("❌ JSON должен содержать объект с тегами")
            return

        await state.update_data(custom_exif=exif_data, profile="custom.json")
        await message.answer(
            "✅ Принял EXIF из текста. Можешь отправлять фото и жать «Обработать фото».",
            reply_markup=settings_keyboard(
                gps=("GPSLatitude" in exif_data or "GPS" in exif_data),
                profile="custom.json",
                strength=(await state.get_data()).get("strength", 2),
                filename_fmt=(await state.get_data()).get("filename_fmt", "IMG_XXXXX.JPG"),
                exif_mode="manual"
            )
        )
    except json.JSONDecodeError:
        # ignore non-JSON/regular chat messages
        return
    except Exception as e:
        await message.answer("❌ Ошибка при разборе JSON: %s" % e)
