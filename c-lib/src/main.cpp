#include <iostream>
#include <thread>
#include <chrono>
#include <string>
#include <vector>
#include <algorithm>
#include <unordered_map>
#include <atomic>
#include <cstring>
#include <bits/stdc++.h>

#include <dev/devs.hpp>

using namespace std;

extern "C"
{

// The camera found by devicesWrapper(), or none. Every wrapper below returns
// without doing anything while there is no camera: calling through a null
// Device crashed the whole Python process (segfault) when none was plugged in.
// The shared_ptr keeps the Device alive even if the SDK drops it from its list.
static shared_ptr<Device> devHolder;
Device* dev = nullptr;

static string productName(ObsbotProductType type)
{
    switch (type)
    {
    case ObsbotProdTiny:
        return "Tiny";
    case ObsbotProdTiny4k:
        return "Tiny4K";
    case ObsbotProdTiny2:
        return "Tiny2";
    case ObsbotProdTiny2Lite:
        return "Tiny2Lite";
    case ObsbotProdTinySE:
        return "TinySE";
    case ObsbotProdMeet:
        return "Meet";
    case ObsbotProdMeet4k:
        return "Meet4K";
    case ObsbotProdMeet2:
        return "Meet2";
    case ObsbotProdMeetSE:
        return "MeetSE";
    case ObsbotProdTailAir:
        return "TailAir";
    case ObsbotProdTail2:
        return "Tail2";
    case ObsbotProdTail2S:
        return "Tail2S";
    case ObsbotProdMe:
        return "Me";
    case ObsbotProdHDMIBox:
        return "HDMIBox";
    case ObsbotProdNDIBox:
        return "NDIBox";
    case ObsbotProdButt:
        return "Butt";
    default:
        return "Unknown";
    }
}

static bool parseInt(const string &value, int &out)
{
    try
    {
        size_t idx = 0;
        int v = stoi(value, &idx);
        if (idx != value.size())
        {
            return false;
        }
        out = v;
        return true;
    }
    catch (...)
    {
        return false;
    }
}

static bool supportsGimbalAngle(ObsbotProductType type)
{
    return type == ObsbotProdTiny2 || type == ObsbotProdTiny2Lite || type == ObsbotProdTinySE
        || type == ObsbotProdTailAir || type == ObsbotProdTail2 || type == ObsbotProdTail2S;
}

static bool supportsGimbalSpeed(ObsbotProductType type)
{
    return type == ObsbotProdTiny || type == ObsbotProdTiny4k || type == ObsbotProdTiny2
        || type == ObsbotProdTiny2Lite || type == ObsbotProdTinySE || type == ObsbotProdTailAir
        || type == ObsbotProdTail2 || type == ObsbotProdTail2S;
}

static bool supportsZoom(ObsbotProductType type)
{
    return type == ObsbotProdTiny || type == ObsbotProdTiny4k || type == ObsbotProdTiny2
        || type == ObsbotProdTiny2Lite || type == ObsbotProdTinySE || type == ObsbotProdMeet
        || type == ObsbotProdMeet4k || type == ObsbotProdMeet2 || type == ObsbotProdMeetSE
        || type == ObsbotProdTailAir || type == ObsbotProdTail2 || type == ObsbotProdTail2S;
}

string getSerialNumber()
{
    if (!dev)
    {
        return "";
    }
    return dev->devSn();
}

// Returns 1 when a camera was found, 0 when not.
int devicesWrapper()
{
    Devices &devices = Devices::get();
    devices.setEnableMdnsScan(true);

    this_thread::sleep_for(chrono::milliseconds(5000));

    list<shared_ptr<Device>> devs = devices.getDevList();

    if (!devs.empty())
    {
        devHolder = devs.front();
        dev = devHolder.get();
        return 1;
    }
    cout << "Libdev.so: Please connect Camera" << endl;
    return 0;
}

void gimbalAngleWrapper(double pitch, double yaw)
{
    if (!dev)
    {
        return;
    }
    if (!supportsGimbalAngle(dev->productType()))
    {
        cout << "Libdev.so: Gimbal angle control not supported for this device.\n";
    }
    else
    {
        double roll = 0;
        int32_t rc = dev->aiSetGimbalMotorAngleR(static_cast<float>(pitch),
            static_cast<float>(yaw), static_cast<float>(roll));
        if (rc != RM_RET_OK)
        {
            cout << "Libdev.so: Failed to set gimbal angle.\n";
        }
    }
}

void gimbalSpeedWrapper(double pitch, double pan)
{
    if (!dev)
    {
        return;
    }
    double roll = 0;
    if (!supportsGimbalSpeed(dev->productType()))
    {
        cout << "Libdev.so: Gimbal speed control not supported for this device.\n";
    }
    else
    {
        int32_t rc = dev->aiSetGimbalSpeedCtrlR(pitch, pan, roll);
        if (rc != RM_RET_OK)
        {
            cout << "Libdev.so: Failed to set gimbal speed.\n";
        }
    }
}

void zoomWrapper(double zoom)
{
    if (!dev)
    {
        return;
    }
    if (!supportsZoom(dev->productType()))
    {
        cout << "Libdev.so: Zoom not supported for this device.\n";
    }
    else
    {
        int32_t rc = dev->cameraSetZoomAbsoluteR(static_cast<float>(zoom));
        if (rc != RM_RET_OK)
        {
            cout << "Libdev.so: Failed to set zoom.\n";
        }
    }
}

void focusWrapper(int focus, bool autoFocus)
{
    if (!dev)
    {
        return;
    }
    int32_t rc = dev->cameraSetFocusAbsolute(focus, autoFocus);
    if (rc != RM_RET_OK)
    {
        cout << "Libdev.so:Failed to set manual focus.\n";
    }
}

static bool parseDeviceStatus(const string &value, Device::DevStatus &out)
{
    if (value == "run")
    {
        out = Device::DevStatusRun;
        return true;
    }
    if (value == "sleep")
    {
        out = Device::DevStatusSleep;
        return true;
    }
    if (value == "privacy")
    {
        out = Device::DevStatusPrivacy;
        return true;
    }
    int numeric = 0;
    if (!parseInt(value, numeric))
    {
        return false;
    }
    out = static_cast<Device::DevStatus>(numeric);
    return true;
}

// Takes a C string: ctypes cannot pass a std::string across extern "C".
void deviceStatusWrapper(const char *arg)
{
    if (!dev || !arg)
    {
        return;
    }
    Device::DevStatus status{};
    if (parseDeviceStatus(arg, status))
    {
        int32_t rc = dev->cameraSetDevRunStatusR(status);
        if (rc != RM_RET_OK)
        {
            cout << "Libdev.so: Failed to set device status.\n";
        }
    }
}

void hdrWrapper(int arg)
{
    if (!dev)
    {
        return;
    }
    int mode = Device::DevWdrModeNone;
    if (arg == 1)
    {
        mode = Device::DevWdrModeDol2TO1;
    }
    int32_t rc = dev->cameraSetWdrR(mode);
    if (rc != RM_RET_OK)
    {
        cout << "Failed to set HDR.\n";
    }
}

void whiteBalanceWrapper(int type, int param)
{
    if (!dev)
    {
        return;
    }
    int32_t rc = dev->cameraSetWhiteBalanceR(static_cast<Device::DevWhiteBalanceType>(type), param);
    if (rc != RM_RET_OK)
    {
        cout << "Failed to set white balance.\n";
    }
}

void exposureWrapper(int shutter_time, bool enable)
{
    if (!dev)
    {
        return;
    }
	int32_t rc = dev->cameraSetExposureAbsolute(shutter_time, enable);
	if (rc != RM_RET_OK)
    {
        cout << "Failed to set Exposure.\n";
    }
}

}
