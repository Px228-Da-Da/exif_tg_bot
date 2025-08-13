import os
import random
import string
import shutil
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from PIL import Image
import json

TMP_DIR = os.getenv("TMP_DIR", "tmp/")
EXIF_PROFILES = os.getenv("EXIF_PROFILES", "profiles/")

os.makedirs(TMP_DIR, exist_ok=True)

# # Динамическое чтение профилей
# def load_profiles():
#     """Загружает все доступные профили из папки profiles"""
#     profiles = {}
#     for filename in os.listdir(EXIF_PROFILES):
#         if filename.endswith('.json'):
#             profile_name = filename
#             profiles[profile_name] = filename
#     return profiles

# PROFILES = load_profiles()

# def get_random_profile():
#     """Возвращает случайный профиль из папки profiles"""
#     profile_files = [f for f in os.listdir(EXIF_PROFILES) if f.endswith('.json')]
#     if not profile_files:
#         return None
#     return random.choice(profile_files)

# pro_files_ = get_random_profile()

# def generate_random_filename(ext=".jpg"):
#     rand_str = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
#     return os.path.join(TMP_DIR, f"IMG_{rand_str}{ext}")

# def recompress_image(input_path, output_path):
#     """Слегка пересохраняет изображение с потерями"""
#     image = Image.open(input_path)
#     image.save(output_path, format='JPEG', quality=90, optimize=True)

# def add_micro_noise(input_path, output_path, strength=2):
#     """Добавляет лёгкий шум к изображению"""
#     import cv2
#     import numpy as np
#     img = cv2.imread(input_path).astype(np.int16)
#     noise = np.random.normal(0, strength, img.shape).astype(np.int16)
#     noised = np.clip(img + noise, 0, 255).astype(np.uint8)
#     cv2.imwrite(output_path, noised)

# def modify_image(input_path, strength=2):
#     """Комбинирует рекомпрессию и лёгкий шум"""
#     tmp_path = generate_random_filename()
#     recompress_image(input_path, tmp_path)
#     add_micro_noise(tmp_path, tmp_path, strength=strength)
#     return tmp_path

# def get_phash(image_path):
#     import imagehash
#     image = Image.open(image_path)
#     return str(imagehash.phash(image))

# def load_exif_profile(name=pro_files_):
#     try:
#         profile_path = Path(EXIF_PROFILES) / name
#         with open(profile_path, 'r', encoding='utf-8') as f:
#             return json.load(f)
#     except Exception as e:
#         print(f"Error loading profile {name}: {e}")
#         return None

# def apply_exif_metadata(image_path, profile_name=None, gps_on=True, fixed_datetime=None, fixed_gps=None, custom_exif_data=None):
#     try:
#         if not os.path.exists(image_path):
#             print(f"Source file {image_path} not found")
#             return False

#         temp_dir = os.path.dirname(image_path)
#         temp_filename = f"temp_{os.path.basename(image_path)}"
#         temp_path = os.path.join(temp_dir, temp_filename)

#         if os.path.exists(temp_path):
#             os.remove(temp_path)

#         shutil.copy2(image_path, temp_path)
#         if not os.path.exists(temp_path):
#             print(f"Failed to create temp file {temp_path}")
#             return False

#         cmd = ["exiftool", "-overwrite_original", "-q"]

#         if custom_exif_data:
#             exif_data = custom_exif_data
#             profile_name = "custom_data"
#         else:
#             if not profile_name:
#                 print("No profile name provided")
#                 return False

#             profile_path = Path(EXIF_PROFILES) / profile_name
#             if not profile_path.exists():
#                 print(f"Profile file {profile_path} not found")
#                 return False

#             with open(profile_path, 'r', encoding='utf-8') as f:
#                 exif_data = json.load(f)

#         # Получаем реальный размер изображения
#         img = Image.open(temp_path)
#         width, height = img.size
#         cmd.extend([
#             f"-ExifImageWidth={width}",
#             f"-ExifImageHeight={height}",
#             f"-PixelXDimension={width}",
#             f"-PixelYDimension={height}"
#         ])

#         # Orientation обработка
#         orientation_value = exif_data.get("Orientation", None)
#         if orientation_value in [3, 5, 8]:
#             img = Image.open(temp_path)
#             if orientation_value == 3:
#                 img = img.transpose(Image.ROTATE_180)
#             elif orientation_value == 5:
#                 img = img.transpose(Image.ROTATE_90).transpose(Image.MIRROR)
#             elif orientation_value == 8:
#                 img = img.transpose(Image.ROTATE_270)
#             img.save(temp_path)
#             cmd.append("-Orientation=1")
#             print(f"[EXIF] Image physically rotated due to Orientation={orientation_value}")

#         # Дата / час
#         if fixed_datetime:
#             date_str = fixed_datetime
#         elif 'DateTimeOriginal' in exif_data:
#             date_str = exif_data['DateTimeOriginal']
#         else:
#             now = datetime.now()
#             past_date = now - timedelta(days=random.randint(0, 365))
#             date_str = past_date.strftime("%Y:%m:%d %H:%M:%S") + f".{random.randint(0, 999):03d}+00:00"

#         # Проверка и обработка субсекунд
#         subsec_time = "000"  # Значение по умолчанию
#         offset_time = "+00:00"  # Значение по умолчанию
#         if '.' in date_str and '+' in date_str:
#             try:
#                 subsec_time = date_str.split('.')[1].split('+')[0]
#                 offset_time = f"+{date_str.split('+')[1]}" if '+' in date_str else "+00:00"
#             except IndexError:
#                 print(f"[EXIF] Invalid date format in date_str: {date_str}")
#         elif '.' in date_str:
#             try:
#                 subsec_time = date_str.split('.')[1]
#             except IndexError:
#                 print(f"[EXIF] Invalid subsecond format in date_str: {date_str}")

#         cmd.extend([
#             f"-DateTimeOriginal={date_str.split('.')[0]}",
#             f"-CreateDate={date_str.split('.')[0]}",
#             f"-ModifyDate={date_str.split('.')[0]}",
#             f"-SubSecTimeOriginal={subsec_time}",
#             f"-OffsetTimeOriginal={offset_time}"
#         ])

#         # GPS
#         no_gps_models = ['X-E4', 'X-T30', 'X100V']
#         if gps_on and fixed_gps:
#             lat = fixed_gps["lat"]
#             lon = fixed_gps["lon"]
#             gps_date = datetime.now().strftime("%Y:%m:%d")
#             gps_time = datetime.now().strftime("%H:%M:%S")
#             cmd.extend([
#                 f"-GPSLatitude={abs(lat)}",
#                 f"-GPSLatitudeRef={'N' if lat >= 0 else 'S'}",
#                 f"-GPSLongitude={abs(lon)}",
#                 f"-GPSLongitudeRef={'E' if lon >= 0 else 'W'}",
#                 f"-GPSAltitude={fixed_gps['alt']}",
#                 f"-GPSImgDirection={fixed_gps['dir']}",
#                 f"-GPSDOP={fixed_gps['dop']}",
#                 f"-GPSDateStamp={gps_date}",
#                 f"-GPSTimeStamp={gps_time}"
#             ])
#         elif exif_data.get('Model') in no_gps_models or not gps_on:
#             cmd.append("-GPS:all=")

#         # Components Configuration
#         cmd.append("-ComponentsConfiguration=Y,Cb,Cr,-")

#         # Фокусный эквивалент
#         aps_c_models = ['X-E4', 'X-T4', 'X-T30', 'X-S10']
#         is_aps_c = exif_data.get('Model') in aps_c_models
#         if 'FocalLength' in exif_data:
#             focal_length = float(exif_data['FocalLength'])
#             if is_aps_c:
#                 focal_length_35mm = int(focal_length * 1.5)
#                 cmd.append(f"-FocalLengthIn35mmFormat={focal_length_35mm}")
#             else:
#                 cmd.append("-FocalLengthIn35mmFormat=")

#         # Допустимые EXIF ключи
#         compatible_tags = {
#             'Make', 'Model', 'Software', 'Artist', 'Copyright',
#             'ExposureTime', 'FNumber', 'ISOSpeedRatings', 'FocalLength',
#             'ImageUniqueID', 'UserComment', 'XResolution', 'YResolution',
#             'ResolutionUnit', 'YCbCrPositioning', 'ExposureProgram',
#             'ExifVersion', 'OffsetTime', 'OffsetTimeOriginal', 'OffsetTimeDigitized',
#             'ComponentsConfiguration', 'ShutterSpeedValue', 'ApertureValue',
#             'BrightnessValue', 'ExposureBiasValue', 'MeteringMode', 'Flash',
#             'ColorSpace', 'SubsecTime', 'SubsecTimeOriginal', 'SubsecTimeDigitized',
#             'ExifImageWidth', 'ExifImageHeight', 'SensingMethod', 'SceneType',
#             'ExposureMode', 'WhiteBalance', 'FocalLengthIn35mmFormat',
#             'SceneCaptureType', 'LensMake', 'LensModel', 'LensSpecification',
#             'LensSerialNumber', 'BodySerialNumber', 'CameraElevationAngle',
#             'DateTimeOriginal', 'DateTimeDigitized', 'DateTime',
#             'FocalPlaneXResolution', 'FocalPlaneYResolution', 'FocalPlaneResolutionUnit'
#         , 'ISO', 'LensInfo', 'CameraModelName'}

#         for key, val in exif_data.items():
#             if key == "Orientation" or key == "FocalLengthIn35mmFormat":
#                 continue
#             if key not in compatible_tags:
#                 continue
#             try:
#                 if isinstance(val, str):
#                     val = val.replace('\x00', '').strip()
#                     cmd.append(f"-{key}={val}")
#                 elif isinstance(val, (int, float)):
#                     if key in ["FNumber", "ApertureValue"]:
#                         new_val = round(val * random.uniform(0.975, 1.025), 2)
#                     elif key in ["ExposureTime", "ShutterSpeedValue"]:
#                         new_val = round(val * random.uniform(0.975, 1.025), 4)
#                     elif key in ["ISOSpeedRatings", "FocalLength"]:
#                         new_val = int(val * random.uniform(0.975, 1.025))
#                     else:
#                         new_val = val
#                     cmd.append(f"-{key}={new_val}")
#                 elif isinstance(val, list):
#                     cmd.append(f"-{key}={' '.join(map(str, val))}")
#             except Exception as exif_field_error:
#                 print(f"[EXIF] Error with key {key}: {exif_field_error}")

#         # Генерация уникальных идентификаторов
#         uid = ''.join(random.choices(string.ascii_letters + string.digits, k=32))
#         cmd.extend([
#             f"-ImageUniqueID={uid}",
#             f"-UserComment=Processed_{uid}_{int(datetime.now().timestamp())}",
#             "-SerialNumber=",
#             "-LensSerialNumber="
#         ])

#         cmd.append(temp_path)
#         result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

#         if result.returncode != 0:
#             print(f"EXIF Error: {result.stderr.decode()}")
#             if os.path.exists(temp_path):
#                 os.remove(temp_path)
#             return False

#         os.remove(image_path)
#         shutil.move(temp_path, image_path)
#         return True

#     except Exception as e:
#         print(f"EXIF Exception: {str(e)}")
#         if 'temp_path' in locals() and os.path.exists(temp_path):
#             os.remove(temp_path)
#         return False

# def clean_tmp():
#     """Удаляет все временные файлы"""
#     shutil.rmtree(TMP_DIR, ignore_errors=True)
#     os.makedirs(TMP_DIR, exist_ok=True)
import os
import random
import string
import shutil
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from PIL import Image
import json

TMP_DIR = os.getenv("TMP_DIR", "tmp/")
EXIF_PROFILES = os.getenv("EXIF_PROFILES", "profiles/")

os.makedirs(TMP_DIR, exist_ok=True)

def load_profiles():
    """Загружает все доступные профили из папки profiles"""
    profiles = {}
    for filename in os.listdir(EXIF_PROFILES):
        if filename.endswith('.json'):
            profile_name = filename
            profiles[profile_name] = filename
    return profiles

PROFILES = load_profiles()

def get_random_profile():
    """Возвращает случайный профиль из папки profiles"""
    profile_files = [f for f in os.listdir(EXIF_PROFILES) if f.endswith('.json')]
    if not profile_files:
        return None
    return random.choice(profile_files)

pro_files_ = get_random_profile()

def generate_random_filename(ext=".jpg"):
    rand_str = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
    return os.path.join(TMP_DIR, f"IMG_{rand_str}{ext}")

def recompress_image(input_path, output_path):
    """Слегка пересохраняет изображение с потерями"""
    image = Image.open(input_path)
    image.save(output_path, format='JPEG', quality=90, optimize=True)

def add_micro_noise(input_path, output_path, strength=2):
    """Добавляет лёгкий шум к изображению"""
    import cv2
    import numpy as np
    img = cv2.imread(input_path).astype(np.int16)
    noise = np.random.normal(0, strength, img.shape).astype(np.int16)
    noised = np.clip(img + noise, 0, 255).astype(np.uint8)
    cv2.imwrite(output_path, noised)

def modify_image(input_path, strength=2):
    """Комбинирует рекомпрессию и лёгкий шум"""
    tmp_path = generate_random_filename()
    recompress_image(input_path, tmp_path)
    add_micro_noise(tmp_path, tmp_path, strength=strength)
    return tmp_path

def get_phash(image_path):
    import imagehash
    image = Image.open(image_path)
    return str(imagehash.phash(image))

def load_exif_profile(name=pro_files_):
    try:
        profile_path = Path(EXIF_PROFILES) / name
        with open(profile_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"Error loading profile {name}: {e}")
        return None

def save_exif_to_json(image_path, output_json_path):
    """
    Извлекает EXIF-метаданные из изображения и сохраняет их в JSON-файл.
    
    Args:
        image_path (str): Путь к изображению.
        output_json_path (str): Путь к выходному JSON-файлу.
    
    Returns:
        bool: True, если успешно, False в случае ошибки.
    """
    try:
        if not os.path.exists(image_path):
            print(f"Изображение {image_path} не найдено")
            return False

        cmd = ["exiftool", "-j", "-a", "-G1", image_path]
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

        if result.returncode != 0:
            print(f"Ошибка exiftool: {result.stderr}")
            return False

        exif_data = json.loads(result.stdout)[0]
        output_path = Path(output_json_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(exif_data, f, ensure_ascii=False, indent=4)

        print(f"Метаданные сохранены в {output_json_path}")
        return True
    except Exception as e:
        print(f"Ошибка сохранения EXIF в JSON: {str(e)}")
        return False

def apply_exif_metadata(image_path, profile_name=None, gps_on=True, fixed_datetime=None, fixed_gps=None, custom_exif_data=None):
    try:
        if not os.path.exists(image_path):
            print(f"Source file {image_path} not found")
            return False

        temp_dir = os.path.dirname(image_path)
        temp_filename = f"temp_{os.path.basename(image_path)}"
        temp_path = os.path.join(temp_dir, temp_filename)

        if os.path.exists(temp_path):
            os.remove(temp_path)

        shutil.copy2(image_path, temp_path)
        if not os.path.exists(temp_path):
            print(f"Failed to create temp file {temp_path}")
            return False

        cmd = ["exiftool", "-overwrite_original", "-q"]

        if custom_exif_data:
            exif_data = custom_exif_data
            profile_name = "custom_data"
        else:
            if not profile_name:
                print("No profile name provided")
                return False

            profile_path = Path(EXIF_PROFILES) / profile_name
            if not profile_path.exists():
                print(f"Profile file {profile_path} not found")
                return False

            with open(profile_path, 'r', encoding='utf-8') as f:
                exif_data = json.load(f)

        # Получаем реальный размер изображения
        img = Image.open(temp_path)
        width, height = img.size
        cmd.extend([
            f"-ExifImageWidth={width}",
            f"-ExifImageHeight={height}",
            f"-PixelXDimension={width}",
            f"-PixelYDimension={height}"
        ])

        # Orientation обработка
        orientation_value = exif_data.get("Orientation", None)
        if orientation_value in [3, 5, 8]:
            img = Image.open(temp_path)
            if orientation_value == 3:
                img = img.transpose(Image.ROTATE_180)
            elif orientation_value == 5:
                img = img.transpose(Image.ROTATE_90).transpose(Image.MIRROR)
            elif orientation_value == 8:
                img = img.transpose(Image.ROTATE_270)
            img.save(temp_path)
            cmd.append("-Orientation=1")
            print(f"[EXIF] Image physically rotated due to Orientation={orientation_value}")

        # Дата / час
        if fixed_datetime:
            date_str = fixed_datetime
        elif 'DateTimeOriginal' in exif_data:
            date_str = exif_data['DateTimeOriginal']
        else:
            now = datetime.now()
            past_date = now - timedelta(days=random.randint(0, 365))
            date_str = past_date.strftime("%Y:%m:%d %H:%M:%S") + f".{random.randint(0, 999):03d}+00:00"

        # Проверка и обработка субсекунд
        subsec_time = "000"
        offset_time = "+00:00"
        if '.' in date_str and '+' in date_str:
            try:
                subsec_time = date_str.split('.')[1].split('+')[0]
                offset_time = f"+{date_str.split('+')[1]}" if '+' in date_str else "+00:00"
            except IndexError:
                print(f"[EXIF] Invalid date format in date_str: {date_str}")
        elif '.' in date_str:
            try:
                subsec_time = date_str.split('.')[1]
            except IndexError:
                print(f"[EXIF] Invalid subsecond format in date_str: {date_str}")

        cmd.extend([
            f"-DateTimeOriginal={date_str.split('.')[0]}",
            f"-CreateDate={date_str.split('.')[0]}",
            f"-ModifyDate={date_str.split('.')[0]}",
            f"-SubSecTimeOriginal={subsec_time}",
            f"-OffsetTimeOriginal={offset_time}"
        ])

        # GPS
        no_gps_models = ['X-E4', 'X-T30', 'X100V']
        if gps_on and fixed_gps:
            lat = fixed_gps["lat"]
            lon = fixed_gps["lon"]
            gps_date = datetime.now().strftime("%Y:%m:%d")
            gps_time = datetime.now().strftime("%H:%M:%S")
            cmd.extend([
                f"-GPSLatitude={abs(lat)}",
                f"-GPSLatitudeRef={'N' if lat >= 0 else 'S'}",
                f"-GPSLongitude={abs(lon)}",
                f"-GPSLongitudeRef={'E' if lon >= 0 else 'W'}",
                f"-GPSAltitude={fixed_gps['alt']}",
                f"-GPSImgDirection={fixed_gps['dir']}",
                f"-GPSDOP={fixed_gps['dop']}",
                f"-GPSDateStamp={gps_date}",
                f"-GPSTimeStamp={gps_time}"
            ])
        elif exif_data.get('Model') in no_gps_models or not gps_on:
            cmd.append("-GPS:all=")

        # Components Configuration
        cmd.append("-ComponentsConfiguration=Y,Cb,Cr,-")

        # Фокусный эквивалент
        aps_c_models = ['X-E4', 'X-T4', 'X-T30', 'X-S10']
        is_aps_c = exif_data.get('Model') in aps_c_models
        if 'FocalLength' in exif_data:
            focal_length_str = str(exif_data['FocalLength']).replace('mm', '').strip()
            try:
                focal_length = float(focal_length_str)
                if is_aps_c:
                    focal_length_35mm = int(focal_length * 1.5)
                    cmd.append(f"-FocalLengthIn35mmFormat={focal_length_35mm}")
                else:
                    cmd.append("-FocalLengthIn35mmFormat=")
                cmd.append(f"-FocalLength={focal_length}")
            except ValueError as e:
                print(f"[EXIF] Invalid FocalLength format: {exif_data['FocalLength']}, error: {e}")
                cmd.append("-FocalLengthIn35mmFormat=")

        # Допустимые EXIF ключи
        compatible_tags = {
            'Make', 'Model', 'Software', 'Artist', 'Copyright',
            'ExposureTime', 'FNumber', 'ISOSpeedRatings', 'FocalLength',
            'ImageUniqueID', 'UserComment', 'XResolution', 'YResolution',
            'ResolutionUnit', 'YCbCrPositioning', 'ExposureProgram',
            'ExifVersion', 'OffsetTime', 'OffsetTimeOriginal', 'OffsetTimeDigitized',
            'ComponentsConfiguration', 'ShutterSpeedValue', 'ApertureValue',
            'BrightnessValue', 'ExposureBiasValue', 'MeteringMode', 'Flash',
            'ColorSpace', 'SubsecTime', 'SubsecTimeOriginal', 'SubsecTimeDigitized',
            'ExifImageWidth', 'ExifImageHeight', 'SensingMethod', 'SceneType',
            'ExposureMode', 'WhiteBalance', 'FocalLengthIn35mmFormat',
            'SceneCaptureType', 'LensMake', 'LensModel', 'LensSpecification',
            'LensSerialNumber', 'BodySerialNumber', 'CameraElevationAngle',
            'DateTimeOriginal', 'DateTimeDigitized', 'DateTime',
            'FocalPlaneXResolution', 'FocalPlaneYResolution', 'FocalPlaneResolutionUnit'
        , 'ISO', 'LensInfo', 'CameraModelName'}

        for key, val in exif_data.items():
            if key == "Orientation" or key == "FocalLengthIn35mmFormat":
                continue
            if key not in compatible_tags:
                continue
            try:
                if isinstance(val, str):
                    val = val.replace('\x00', '').strip()
                    cmd.append(f"-{key}={val}")
                elif isinstance(val, (int, float)):
                    if key in ["FNumber", "ApertureValue"]:
                        new_val = round(val * random.uniform(0.975, 1.025), 2)
                    elif key in ["ExposureTime", "ShutterSpeedValue"]:
                        new_val = round(val * random.uniform(0.975, 1.025), 4)
                    elif key in ["ISOSpeedRatings", "FocalLength"]:
                        new_val = int(val * random.uniform(0.975, 1.025))
                    else:
                        new_val = val
                    cmd.append(f"-{key}={new_val}")
                elif isinstance(val, list):
                    cmd.append(f"-{key}={' '.join(map(str, val))}")
            except Exception as exif_field_error:
                print(f"[EXIF] Error with key {key}: {exif_field_error}")

        # Генерация уникальных идентификаторов
        uid = ''.join(random.choices(string.ascii_letters + string.digits, k=32))
        cmd.extend([
            f"-ImageUniqueID={uid}",
            f"-UserComment=Processed_{uid}_{int(datetime.now().timestamp())}",
            "-SerialNumber=",
            "-LensSerialNumber="
        ])

        cmd.append(temp_path)
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        if result.returncode != 0:
            print(f"EXIF Error: {result.stderr.decode()}")
            if os.path.exists(temp_path):
                os.remove(temp_path)
            return False

        os.remove(image_path)
        shutil.move(temp_path, image_path)

        # Сохраняем EXIF в JSON
        json_output_path = os.path.join(EXIF_PROFILES, f"exif_{os.path.basename(image_path)}.json")
        save_exif_to_json(image_path, json_output_path)

        return True

    except Exception as e:
        print(f"EXIF Exception: {str(e)}")
        if 'temp_path' in locals() and os.path.exists(temp_path):
            os.remove(temp_path)
        return False

def clean_tmp():
    """Удаляет все временные файлы"""
    shutil.rmtree(TMP_DIR, ignore_errors=True)
    os.makedirs(TMP_DIR, exist_ok=True)
