#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试 EasyOCR 是否正确安装和工作
"""
import sys
import os

def test_easyocr():
    """测试 EasyOCR 安装"""
    print("=" * 60)
    print("EasyOCR 安装测试")
    print("=" * 60)
    
    # 测试导入
    print("\n1. 测试导入 easyocr...")
    try:
        import easyocr
        print("   ✓ easyocr 导入成功")
        print(f"   版本: {easyocr.__version__ if hasattr(easyocr, '__version__') else '未知'}")
    except ImportError as e:
        print(f"   ✗ easyocr 导入失败: {e}")
        return False
    
    # 测试导入 torch
    print("\n2. 测试导入 torch...")
    try:
        import torch
        print("   ✓ torch 导入成功")
        print(f"   版本: {torch.__version__}")
        print(f"   CUDA 可用: {torch.cuda.is_available()}")
    except ImportError as e:
        print(f"   ✗ torch 导入失败: {e}")
        return False
    
    # 测试初始化 Reader
    print("\n3. 测试初始化 EasyOCR Reader...")
    try:
        print("   正在初始化 Reader（首次运行会下载模型，可能需要几分钟）...")
        reader = easyocr.Reader(['ch_sim', 'en'], gpu=False)
        print("   ✓ Reader 初始化成功")
    except Exception as e:
        print(f"   ✗ Reader 初始化失败: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # 测试识别
    print("\n4. 测试 OCR 识别...")
    try:
        # 创建一个简单的测试图像
        from PIL import Image, ImageDraw, ImageFont
        import tempfile
        
        # 创建测试图像
        img = Image.new('RGB', (200, 100), color='white')
        draw = ImageDraw.Draw(img)
        
        # 尝试使用默认字体
        try:
            # Windows 系统
            font = ImageFont.truetype("C:\\Windows\\Fonts\\simhei.ttf", 30)
        except:
            try:
                # Linux 系统
                font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 30)
            except:
                # 使用默认字体
                font = ImageFont.load_default()
        
        draw.text((10, 30), "Hello 你好", fill='black', font=font)
        
        # 保存测试图像
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as f:
            test_image_path = f.name
            img.save(test_image_path)
        
        print(f"   测试图像已保存到: {test_image_path}")
        
        # 进行识别
        print("   正在进行 OCR 识别...")
        results = reader.readtext(test_image_path, detail=0)
        text = '\n'.join(results) if results else ""
        
        print(f"   ✓ OCR 识别成功")
        print(f"   识别结果: {text}")
        
        # 清理测试图像
        os.unlink(test_image_path)
        
    except Exception as e:
        print(f"   ✗ OCR 识别失败: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    print("\n" + "=" * 60)
    print("✓ 所有测试通过！EasyOCR 已正确安装")
    print("=" * 60)
    return True

if __name__ == '__main__':
    success = test_easyocr()
    sys.exit(0 if success else 1)
