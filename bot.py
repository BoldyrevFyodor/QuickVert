import asyncio
import logging
import os
import tempfile
from io import BytesIO
from typing import Dict, List, Optional

import aiofiles
from PIL import Image
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from skimage import io as sk_io

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import (
    Message, CallbackQuery, InlineKeyboardButton,
    FSInputFile, Document
)
from aiogram.utils.keyboard import InlineKeyboardBuilder

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Конфигурация
API_TOKEN = '8315043574:AAFu84vJ9yYTBmmETSf_BACWPqcol67c19U'

# Поддерживаемые форматы
SUPPORTED_IMAGE_FORMATS = ['jpg', 'jpeg', 'png', 'webp', 'bmp', 'ppm']
SUPPORTED_DOCUMENT_FORMATS = ['txt', 'md']
ALL_FORMATS = SUPPORTED_IMAGE_FORMATS + ['pdf']

# Хранилище файлов
file_storage: Dict[int, Dict] = {}

# Инициализация бота
bot = Bot(token=API_TOKEN, timeout=60)
dp = Dispatcher()


class ImageConverter:
    """Класс для конвертации изображений между различными форматами"""

    @staticmethod
    async def convert_to_pdf(input_path: str, output_path: str) -> bool:
        """
        Конвертирует изображение в PDF с сохранением пропорций
        и автоматическим масштабированием под страницу A4
        """
        try:
            with Image.open(input_path) as img:
                # Конвертация в RGB если нужно
                if img.mode in ('RGBA', 'P'):
                    img = img.convert('RGB')

                c = canvas.Canvas(output_path, pagesize=A4)
                page_width, page_height = A4
                img_width, img_height = img.size
                aspect_ratio = img_width / img_height

                # Интеллектуальное масштабирование
                max_width = page_width - 100
                max_height = page_height - 100

                if img_width > max_width or img_height > max_height:
                    if aspect_ratio > 1:
                        new_width = max_width
                        new_height = new_width / aspect_ratio
                    else:
                        new_height = max_height
                        new_width = new_height * aspect_ratio
                else:
                    new_width, new_height = img_width, img_height

                # Центрирование на странице
                x = (page_width - new_width) / 2
                y = (page_height - new_height) / 2

                c.drawImage(input_path, x, y, new_width, new_height)
                c.save()
                return True

        except Exception as e:
            logger.error(f"Ошибка конвертации изображения в PDF: {e}")
            return False

    @staticmethod
    async def convert_between_formats(input_path: str, output_path: str, target_format: str) -> bool:
        """
        Конвертирует изображение между поддерживаемыми растровыми форматами
        """
        try:
            img = sk_io.imread(input_path)
            sk_io.imsave(output_path, img)
            return True
        except Exception as e:
            logger.error(f"Ошибка конвертации в {target_format}: {e}")
            return False


class DocumentConverter:
    """Класс для конвертации текстовых документов в PDF"""

    @staticmethod
    async def convert_txt_to_pdf(input_path: str, output_path: str) -> bool:
        """
        Конвертирует текстовый файл в форматированный PDF документ
        с автоматическим переносом строк и разбиением на страницы
        """
        try:
            async with aiofiles.open(input_path, 'r', encoding='utf-8') as f:
                content = await f.read()

            c = canvas.Canvas(output_path, pagesize=A4)
            width, height = A4

            # Настройки форматирования текста
            c.setFont("Helvetica", 12)
            line_height = 14
            margin = 50

            y_position = height - margin
            lines = content.split('\n')

            for line in lines:
                if y_position < margin:
                    c.showPage()  # Новая страница
                    c.setFont("Helvetica", 12)
                    y_position = height - margin

                # Обработка длинных строк с переносом
                words = line.split()
                current_line = ""

                for word in words:
                    test_line = f"{current_line} {word}".strip()
                    if c.stringWidth(test_line) < (width - 2 * margin):
                        current_line = test_line
                    else:
                        if current_line:
                            c.drawString(margin, y_position, current_line)
                            y_position -= line_height
                        current_line = word

                if current_line:
                    c.drawString(margin, y_position, current_line)
                    y_position -= line_height

                y_position -= line_height * 0.5  # Межстрочный интервал

            c.save()
            return True

        except Exception as e:
            logger.error(f"Ошибка конвертации TXT в PDF: {e}")
            return False

    @staticmethod
    async def convert_markdown_to_pdf(input_path: str, output_path: str) -> bool:
        """
        Конвертирует Markdown файл в PDF с базовой поддержкой разметки
        """
        try:
            async with aiofiles.open(input_path, 'r', encoding='utf-8') as f:
                content = await f.read()

            c = canvas.Canvas(output_path, pagesize=A4)
            width, height = A4

            c.setFont("Helvetica", 12)
            y_position = height - 50
            line_height = 14

            for line in content.split('\n'):
                if y_position < 50:
                    c.showPage()
                    c.setFont("Helvetica", 12)
                    y_position = height - 50

                # Базовая обработка Markdown разметки
                if line.startswith('# '):
                    c.setFont("Helvetica-Bold", 16)
                    c.drawString(50, y_position, line[2:].strip())
                    c.setFont("Helvetica", 12)
                    y_position -= line_height * 1.5
                elif line.startswith('## '):
                    c.setFont("Helvetica-Bold", 14)
                    c.drawString(50, y_position, line[3:].strip())
                    c.setFont("Helvetica", 12)
                    y_position -= line_height * 1.3
                elif line.startswith('- '):
                    c.drawString(70, y_position, f"• {line[2:].strip()}")
                    y_position -= line_height
                else:
                    c.drawString(50, y_position, line.strip())
                    y_position -= line_height

                y_position -= 2  # Дополнительный интервал

            c.save()
            return True

        except Exception as e:
            logger.error(f"Ошибка конвертации Markdown в PDF: {e}")
            return False


class FileTypeDetector:
    """Класс для определения типов файлов"""

    @staticmethod
    def detect_file_type(filename: str) -> str:
        """Определяет тип файла по расширению"""
        ext = filename.lower().split('.')[-1]

        if ext in ['jpg', 'jpeg', 'png', 'webp', 'bmp', 'ppm', 'gif']:
            return 'image'
        elif ext in ['txt', 'md']:
            return 'document'
        else:
            return 'unknown'

    @staticmethod
    def get_available_formats(file_type: str) -> List[str]:
        """Возвращает доступные форматы для конвертации"""
        if file_type == 'image':
            return ALL_FORMATS
        elif file_type == 'document':
            return ['pdf']
        else:
            return []


async def safe_request(func, *args, max_retries: int = 3, **kwargs):
    """Безопасный запрос с повторными попытками"""
    for attempt in range(max_retries):
        try:
            return await func(*args, **kwargs)
        except Exception as e:
            if attempt == max_retries - 1:
                logger.error(f"Ошибка после {max_retries} попыток: {e}")
                raise e
            wait_time = 2 ** attempt
            logger.warning(f"Попытка {attempt + 1}/{max_retries} не удалась. Ждем {wait_time} сек...")
            await asyncio.sleep(wait_time)


@dp.message(CommandStart())
async def send_welcome(message: Message):
    """Обработчик команды /start"""
    welcome_text = """
🎯 *QuickVert Bot* - Универсальный конвертер файлов

*Поддерживаемые форматы:*

📷 *Изображения:* JPG, PNG, WEBP, BMP → PDF и другие форматы
📄 *Документы:* TXT, MD → PDF

*Как использовать:*
1. Отправьте файл или изображение
2. Выберите желаемый формат
3. Получите конвертированный файл

Бот сохраняет качество и пропорции файлов при конвертации!
"""
    await message.answer(welcome_text, parse_mode='Markdown')


@dp.message(Command('help'))
async def send_help(message: Message):
    """Обработчик команды /help"""
    help_text = """
🆘 *Помощь по использованию QuickVert*

*Доступные команды:*
/start - Начало работы
/help - Эта справка
/formats - Список поддерживаемых форматов

*Примеры использования:*
• Отправьте фото → выберите PNG → получите PNG файл
• Отправьте TXT документ → выберите PDF → получите PDF
• Отправьте изображение → выберите PDF → получите PDF документ

*Ограничения:*
• Максимальный размер файла: 20 МБ
• Поддерживаются только указанные форматы
"""
    await message.answer(help_text, parse_mode='Markdown')


@dp.message(Command('formats'))
async def show_formats(message: Message):
    """Обработчик команды /formats"""
    formats_text = """
📋 *Поддерживаемые форматы конвертации:*

*Изображения:*
• Входные: JPG, JPEG, PNG, WEBP, BMP, PPM
• Выходные: PDF, JPG, PNG, WEBP, BMP, PPM

*Документы:*
• Входные: TXT, MD (Markdown)
• Выходные: PDF

*Особенности:*
• PDF создается с сохранением пропорций
• Текст автоматически форматируется
• Поддержка русского языка
"""
    await message.answer(formats_text, parse_mode='Markdown')


@dp.message(F.photo)
async def handle_image(message: Message):
    """Обработка изображений"""
    try:
        file_id = message.photo[-1].file_id
        message_id = message.message_id
        file_storage[message_id] = {
            'file_id': file_id,
            'type': 'image',
            'filename': f'image_{message_id}.jpg'
        }

        keyboard = InlineKeyboardBuilder()

        # Добавляем кнопки для форматов изображений
        for fmt in SUPPORTED_IMAGE_FORMATS:
            keyboard.add(InlineKeyboardButton(
                text=fmt.upper(),
                callback_data=f"image:{fmt}:{message_id}"
            ))

        # Добавляем кнопку для PDF
        keyboard.add(InlineKeyboardButton(
            text="📄 PDF",
            callback_data=f"image:pdf:{message_id}"
        ))

        keyboard.adjust(3)  # 3 кнопки в ряд

        await message.answer(
            "🖼 Выберите формат для конвертации изображения:",
            reply_markup=keyboard.as_markup()
        )

    except Exception as e:
        logger.error(f"Ошибка в handle_image: {e}")
        await message.answer("❌ Произошла ошибка при обработке изображения")


@dp.message(F.document)
async def handle_document(message: Message):
    """Обработка документов"""
    try:
        document: Document = message.document
        filename = document.file_name

        if not filename:
            await message.answer("❌ Не удалось определить тип файла.")
            return

        detector = FileTypeDetector()
        file_type = detector.detect_file_type(filename)

        if file_type == 'unknown':
            await message.answer("❌ Этот формат файла не поддерживается.")
            return

        message_id = message.message_id
        file_storage[message_id] = {
            'file_id': document.file_id,
            'type': file_type,
            'filename': filename
        }

        available_formats = detector.get_available_formats(file_type)

        keyboard = InlineKeyboardBuilder()
        for fmt in available_formats:
            keyboard.add(InlineKeyboardButton(
                text=fmt.upper(),
                callback_data=f"{file_type}:{fmt}:{message_id}"
            ))

        await message.answer(
            f"📄 Конвертировать {filename} в:",
            reply_markup=keyboard.as_markup()
        )

    except Exception as e:
        logger.error(f"Ошибка в handle_document: {e}")
        await message.answer("❌ Произошла ошибка при обработке документа")


@dp.callback_query(F.data)
async def process_callback(callback_query: CallbackQuery):
    """Обработчик callback запросов от инлайн-кнопок"""
    try:
        await bot.answer_callback_query(callback_query.id)

        if callback_query.data.count(':') != 2:
            await callback_query.message.answer("❌ Ошибка формата данных")
            return

        file_type, target_format, message_id_str = callback_query.data.split(':')
        message_id = int(message_id_str)
        file_data = file_storage.get(message_id)

        if not file_data:
            await callback_query.message.answer("❌ Файл не найден. Отправьте файл заново.")
            return

        file_id = file_data['file_id']
        original_filename = file_data.get('filename', 'file')

        # Уведомляем пользователя о начале обработки
        await callback_query.message.edit_text("🔄 Обрабатываю файл...")

        # Скачиваем файл
        file_info = await safe_request(bot.get_file, file_id)
        file_content = await safe_request(bot.download_file, file_info.file_path)

        # Создаем временные файлы
        with tempfile.NamedTemporaryFile(delete=False, suffix=f'.{file_type}') as temp_input:
            temp_input_path = temp_input.name

        with tempfile.NamedTemporaryFile(delete=False, suffix=f'.{target_format}') as temp_output:
            temp_output_path = temp_output.name

        try:
            # Сохраняем исходный файл
            file_data = file_content.read()
            with open(temp_input_path, 'wb') as f:
                f.write(file_data)

            success = False

            # Выбираем метод конвертации в зависимости от типа файла и целевого формата
            if file_type == 'image':
                converter = ImageConverter()
                if target_format == 'pdf':
                    success = await converter.convert_to_pdf(temp_input_path, temp_output_path)
                else:
                    success = await converter.convert_between_formats(temp_input_path, temp_output_path, target_format)

            elif file_type == 'document':
                converter = DocumentConverter()
                if target_format == 'pdf':
                    if original_filename.endswith('.md'):
                        success = await converter.convert_markdown_to_pdf(temp_input_path, temp_output_path)
                    else:
                        success = await converter.convert_txt_to_pdf(temp_input_path, temp_output_path)

            if success and os.path.exists(temp_output_path):
                # Отправляем конвертированный файл
                output_filename = f"converted_{message_id}.{target_format}"
                input_file = FSInputFile(temp_output_path, filename=output_filename)

                caption_map = {
                    'pdf': '📄 PDF документ готов!',
                    'txt': '📝 Текстовый файл',
                    'jpg': '🖼 Изображение JPG',
                    'png': '🖼 Изображение PNG',
                    'webp': '🖼 Изображение WEBP'
                }

                caption = caption_map.get(target_format, f"Файл в формате {target_format.upper()}")

                await safe_request(
                    bot.send_document,
                    callback_query.from_user.id,
                    input_file,
                    caption=caption
                )

                logger.info(
                    f"Успешная конвертация: {file_type} → {target_format} для пользователя {callback_query.from_user.id}")

            else:
                await callback_query.message.answer("❌ Ошибка при конвертации файла")

        except Exception as e:
            logger.error(f"Ошибка конвертации: {e}")
            await callback_query.message.answer(f"❌ Произошла ошибка при конвертации: {str(e)}")

        finally:
            # Очистка временных файлов
            for temp_file in [temp_input_path, temp_output_path]:
                try:
                    if os.path.exists(temp_file):
                        os.remove(temp_file)
                except Exception as e:
                    logger.warning(f"Не удалось удалить временный файл {temp_file}: {e}")

        # Удаляем из хранилища
        if message_id in file_storage:
            del file_storage[message_id]

    except Exception as e:
        logger.error(f"Ошибка в process_callback: {e}")
        await callback_query.message.answer("❌ Произошла непредвиденная ошибка")


async def main():
    """Основная функция запуска бота"""
    try:
        logger.info("🚀 Запуск QuickVert бота...")

        # Проверяем подключение к Telegram API
        bot_info = await safe_request(bot.get_me)
        logger.info(f"✅ Бот @{bot_info.username} успешно запущен!")

        # Запускаем опрос
        await dp.start_polling(bot, skip_updates=True)

    except Exception as e:
        logger.error(f"❌ Критическая ошибка при запуске: {e}")


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("🛑 Бот остановлен пользователем")
    except Exception as e:
        logger.error(f"💥 Непредвиденная ошибка: {e}")
