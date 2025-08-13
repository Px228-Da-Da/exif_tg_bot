# # # keyboards.py (остается без изменений)
# # from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
# # import random

# # from utils import PROFILES, get_random_profile

# # # Используем случайный профиль по умолчанию
# # pro_files_ = get_random_profile()

# # def settings_keyboard(gps=True, profile=pro_files_, strength=2, filename_fmt="IMG_XXXXX.JPG", exif_mode="random"):
# #     gps_text = "📍 GPS: ON" if gps else "📍 GPS: OFF"
# #     exif_mode_text = "📷 EXIF: 🎲 Random"
# #     strength_map = {2: "🟢 Лёгкая", 4: "🟡 Средняя", 6: "🔴 Сильная"}
# #     strength_text = f"🧪 Уникализация: {strength_map.get(strength, strength)}"
# #     name_text = f"📁 Имя: {filename_fmt}"

# #     return InlineKeyboardMarkup(inline_keyboard=[
# #         [
# #             InlineKeyboardButton(text=gps_text, callback_data="toggle_gps"),
# #             InlineKeyboardButton(text=exif_mode_text, callback_data="open_exif_mode_menu")
# #         ],
# #         [
# #             InlineKeyboardButton(text=strength_text, callback_data="change_strength"),
# #             InlineKeyboardButton(text=name_text, callback_data="change_filename")
# #         ],
# #         [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_main")]
# #     ])

# # def exif_mode_keyboard():
# #     return InlineKeyboardMarkup(inline_keyboard=[
# #         [InlineKeyboardButton(text="🎲 Random EXIF (ON)", callback_data="set_exif_mode_random")],
# #         [InlineKeyboardButton(text="✏️ Ввести EXIF вручную", callback_data="enter_exif_manually")],
# #         [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_settings")]
# #     ])

# # def profile_selection_keyboard(current_profile):
# #     keyboard = []
# #     for profile_name in PROFILES:
# #         # Отображаем имя профиля без расширения .json
# #         display_name = profile_name.replace('.json', '')
# #         keyboard.append([
# #             InlineKeyboardButton(
# #                 text=f"{'✅' if profile_name == current_profile else '🔘'} {display_name}",
# #                 callback_data=f"select_profile_{profile_name}"
# #             )
# #         ])
# #     keyboard.append([InlineKeyboardButton(text="🎲 Случайный", callback_data="select_profile_random")])
# #     keyboard.append([InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_exif_menu")])
# #     return InlineKeyboardMarkup(inline_keyboard=keyboard)

# # def exif_menu_keyboard():
# #     return InlineKeyboardMarkup(inline_keyboard=[
# #         [InlineKeyboardButton(text="📝 Ввести EXIF вручну", callback_data="enter_exif_manually")],
# #         [InlineKeyboardButton(text="📁 Вибрати профіль", callback_data="change_profile")],
# #         [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_settings")]
# #     ])

# # def main_menu_keyboard():
# #     return InlineKeyboardMarkup(inline_keyboard=[
# #         [InlineKeyboardButton(text="⚙️ Настройки", callback_data="open_settings")]
# #     ])
# # keyboards.py
# from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
# import random
# from utils import PROFILES, get_random_profile

# # Используем случайный профиль по умолчанию
# pro_files_ = get_random_profile()

# def settings_keyboard(gps=True, profile=pro_files_, strength=2, filename_fmt="IMG_XXXXX.JPG", exif_mode="random"):
#     gps_text = "📍 GPS: ON" if gps else "📍 GPS: OFF"
#     exif_mode_text = "📷 EXIF: 🎲 Random" if exif_mode == "random" else "📷 EXIF: ✏️ Ручной"
#     strength_map = {2: "🟢 Лёгкая", 4: "🟡 Средняя", 6: "🔴 Сильная"}
#     strength_text = f"🧪 Уникализация: {strength_map.get(strength, strength)}"
#     name_text = f"📁 Имя: {filename_fmt}"

#     return InlineKeyboardMarkup(inline_keyboard=[
#         [
#             InlineKeyboardButton(text=gps_text, callback_data="toggle_gps"),
#             InlineKeyboardButton(text=exif_mode_text, callback_data="open_exif_mode_menu")
#         ],
#         [
#             InlineKeyboardButton(text=strength_text, callback_data="change_strength"),
#             InlineKeyboardButton(text=name_text, callback_data="change_filename")
#         ],
#         [InlineKeyboardButton(text="🔄 Обработать фото", callback_data="process_photos")]
#     ])

# def exif_mode_keyboard():
#     return InlineKeyboardMarkup(inline_keyboard=[
#         [InlineKeyboardButton(text="🎲 Random EXIF", callback_data="set_exif_mode_random")],
#         [InlineKeyboardButton(text="✏️ Ввести EXIF вручную", callback_data="enter_exif_manually")],
#         [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_settings")]
#     ])

# def profile_selection_keyboard(current_profile):
#     keyboard = []
#     for profile_name in PROFILES:
#         display_name = profile_name.replace('.json', '')
#         keyboard.append([
#             InlineKeyboardButton(
#                 text=f"{'✅' if profile_name == current_profile else '🔘'} {display_name}",
#                 callback_data=f"select_profile_{profile_name}"
#             )
#         ])
#     keyboard.append([InlineKeyboardButton(text="🎲 Случайный", callback_data="select_profile_random")])
#     keyboard.append([InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_settings")])
#     return InlineKeyboardMarkup(inline_keyboard=keyboard)

# def main_menu_keyboard():
#     return ReplyKeyboardMarkup(
#         keyboard=[
#             [KeyboardButton(text="⚙️ Настройки")]
#         ],
#         resize_keyboard=True,
#         input_field_placeholder="Отправьте фото или выберите действие"
#     )
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
import random
from utils import PROFILES, get_random_profile

pro_files_ = get_random_profile()

def settings_keyboard(gps=True, profile=pro_files_, strength=2, filename_fmt="IMG_XXXXX.JPG", exif_mode="random"):
    gps_text = "📍 GPS: ON" if gps else "📍 GPS: OFF"
    exif_mode_text = "📷 EXIF: 🎲 Random" if exif_mode == "random" else "📷 EXIF: ✏️ Ручной"
    strength_map = {2: "🟢 Лёгкая", 4: "🟡 Средняя", 6: "🔴 Сильная"}
    strength_text = f"🧪 Уникализация: {strength_map.get(strength, strength)}"
    name_text = f"📁 Имя: {filename_fmt}"

    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text=gps_text, callback_data="toggle_gps"),
            InlineKeyboardButton(text=exif_mode_text, callback_data="open_exif_mode_menu")
        ],
        [
            InlineKeyboardButton(text=strength_text, callback_data="change_strength"),
            InlineKeyboardButton(text=name_text, callback_data="change_filename")
        ],
        [InlineKeyboardButton(text="🔄 Обработать фото", callback_data="process_photos")]
    ])

def exif_mode_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎲 Random EXIF", callback_data="set_exif_mode_random")],
        [InlineKeyboardButton(text="✏️ Ввести EXIF вручную", callback_data="enter_exif_manually")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_settings")]
    ])

def profile_selection_keyboard(current_profile):
    keyboard = []
    for profile_name in PROFILES:
        display_name = profile_name.replace('.json', '')
        keyboard.append([
            InlineKeyboardButton(
                text=f"{'✅' if profile_name == current_profile else '🔘'} {display_name}",
                callback_data=f"select_profile_{profile_name}"
            )
        ])
    keyboard.append([InlineKeyboardButton(text="🎲 Случайный", callback_data="select_profile_random")])
    keyboard.append([InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_settings")])
    return InlineKeyboardMarkup(inline_keyboard=keyboard)

def main_menu_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="⚙️ Настройки")]
        ],
        resize_keyboard=True,
        input_field_placeholder="Отправьте фото или выберите действие"
    )