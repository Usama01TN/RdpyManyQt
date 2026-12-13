# coding=utf-8
#
# Copyright (c) 2014-2015 Sylvain Peyrefitte
# Modified (c) 2026 UsamaTN <ininou.oussematn@gmail.com> - RdpyManyQt, see CHANGELOG.md
#
# This file is part of rdpy.
#
# rdpy is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program. If not, see <https://www.gnu.org/licenses/>.
#
"""
Implement the main graphic layer
In this layer are managed all mains bitmap update orders end user inputs
"""
from __future__ import absolute_import, division, print_function
from struct import unpack_from
from rdpy.core.error import CallPureVirtualFuntion
from rdpy.core.type import ArrayType, Stream
from rdpy.core.layer import LayerAutomata
from rdpy.protocol.rdp import tpkt
from rdpy.core import log
from . import data, caps


class PDUClientListener(object):
    """
    @summary: Interface for PDU client automata listener
    """

    def onReady(self):
        """
        @summary: Event call when PDU layer is ready to send events
        """
        raise CallPureVirtualFuntion(
            u'%s:%s defined by interface %s' % (self.__class__, u'onReady', u'PDUClientListener'))

    def onSessionReady(self):
        """
        @summary: Event call when Windows session is ready
        """
        raise CallPureVirtualFuntion(
            u'%s:%s defined by interface %s' % (self.__class__, u'onSessionReady', u'PDUClientListener'))

    def onUpdate(self, rectangles):
        """
        @summary: call when a bitmap data is received from update PDU
        @param rectangles: [pdu.BitmapData] struct
        """
        raise CallPureVirtualFuntion(
            u'%s:%s defined by interface %s' % (self.__class__, u'onUpdate', u'PDUClientListener'))

    def onPointerHide(self):
        """
        @summary: call when server requests the pointer to be hidden
        """
        pass

    def onPointerCached(self, cacheIndex):
        """
        @summary: call when server switches to a previously cached pointer
        @param cacheIndex: index of cached pointer
        """
        pass

    def onPointerUpdate(self, xorBpp, cacheIndex, hotSpotX, hotSpotY, width, height, andMask, xorMask):
        """
        @summary: call when server sends a new pointer shape
        @param xorBpp: bits per pixel of XOR mask
        @param cacheIndex: cache index to store this pointer
        @param hotSpotX: hotspot X coordinate
        @param hotSpotY: hotspot Y coordinate
        @param width: pointer width
        @param height: pointer height
        @param andMask: AND mask data
        @param xorMask: XOR mask data
        """
        pass

    def recvDstBltOrder(self, order):
        """
        @param order: rectangle order
        """
        pass


class PDUServerListener(object):
    """
    @summary: Interface for PDU server automata listener
    """

    def onReady(self):
        """
        @summary: Event call when PDU layer is ready to send update
        """
        raise CallPureVirtualFuntion(u'%s:%s defined by interface %s' % (self.__class__, u'onReady', u'PDUServerListener'))

    def onSlowPathInput(self, slowPathInputEvents):
        """
        @summary: Event call when slow path input are available
        @param slowPathInputEvents: [data.SlowPathInputEvent]
        """
        raise CallPureVirtualFuntion(
            u'%s:%s defined by interface %s' % (self.__class__, u'onSlowPathInput', u'PDUServerListener'))


class PDULayer(LayerAutomata, tpkt.IFastPathListener):
    """
    @summary: Global channel for MCS that handle session
    identification user, licensing management, and capabilities exchange
    """

    def __init__(self):
        LayerAutomata.__init__(self, None)
        #server capabilities
        self._serverCapabilities = {
            caps.CapsType.CAPSTYPE_GENERAL: caps.Capability(caps.GeneralCapability()),
            caps.CapsType.CAPSTYPE_BITMAP: caps.Capability(caps.BitmapCapability()),
            caps.CapsType.CAPSTYPE_ORDER: caps.Capability(caps.OrderCapability()),
            caps.CapsType.CAPSTYPE_POINTER: caps.Capability(caps.PointerCapability(isServer=True)),
            caps.CapsType.CAPSTYPE_INPUT: caps.Capability(caps.InputCapability()),
            caps.CapsType.CAPSTYPE_VIRTUALCHANNEL: caps.Capability(caps.VirtualChannelCapability()),
            caps.CapsType.CAPSTYPE_FONT: caps.Capability(caps.FontCapability()),
            caps.CapsType.CAPSTYPE_COLORCACHE: caps.Capability(caps.ColorCacheCapability()),
            caps.CapsType.CAPSTYPE_SHARE: caps.Capability(caps.ShareCapability())
        }
        #client capabilities
        self._clientCapabilities = {
            caps.CapsType.CAPSTYPE_GENERAL: caps.Capability(caps.GeneralCapability()),
            caps.CapsType.CAPSTYPE_BITMAP: caps.Capability(caps.BitmapCapability()),
            caps.CapsType.CAPSTYPE_ORDER: caps.Capability(caps.OrderCapability()),
            caps.CapsType.CAPSTYPE_BITMAPCACHE_REV2: caps.Capability(caps.BitmapCache2Capability()),
            caps.CapsType.CAPSTYPE_CONTROL: caps.Capability(caps.ControlCapability()),
            caps.CapsType.CAPSTYPE_ACTIVATION: caps.Capability(caps.WindowActivationCapability()),
            caps.CapsType.CAPSTYPE_POINTER: caps.Capability(caps.PointerCapability(isServer=True)),
            caps.CapsType.CAPSTYPE_SHARE: caps.Capability(caps.ShareCapability()),
            caps.CapsType.CAPSTYPE_COLORCACHE: caps.Capability(caps.ColorCacheCapability()),
            caps.CapsType.CAPSTYPE_INPUT: caps.Capability(caps.InputCapability()),
            caps.CapsType.CAPSTYPE_FONT: caps.Capability(caps.FontCapability()),
            caps.CapsType.CAPSTYPE_BRUSH: caps.Capability(caps.BrushCapability()),
            caps.CapsType.CAPSTYPE_GLYPHCACHE: caps.Capability(caps.GlyphCapability()),
            caps.CapsType.CAPSTYPE_VIRTUALCHANNEL: caps.Capability(caps.VirtualChannelCapability()),
            caps.CapsType.CAPSTYPE_SOUND: caps.Capability(caps.SoundCapability()),
            caps.CapsType.CAPSETTYPE_MULTIFRAGMENTUPDATE: caps.Capability(caps.MultiFragmentUpdate()),
            caps.CapsType.CAPSETTYPE_COMPDESK: caps.Capability(caps.DesktopCompositionCapability()),
            caps.CapsType.CAPSTYPE_RAIL: caps.Capability(caps.RemoteProgramsCapability()),
            caps.CapsType.CAPSETTYPE_SURFACE_COMMANDS: caps.Capability(caps.SurfaceCommandsCapability()),
            caps.CapsType.CAPSETTYPE_LARGE_POINTER: caps.Capability(caps.LargePointerCapability()),
            caps.CapsType.CAPSETTYPE_BITMAP_CODECS: caps.Capability(caps.BitmapCodecsCapability()),
            caps.CapsType.CAPSSETTYPE_FRAME_ACKNOWLEDGE: caps.Capability(caps.FrameAcknowledgeCapability()),
        }
        #share id between client and server
        self._shareId = 0x103EA
        #enable or not fast path
        self._fastPathSender = None

    def setFastPathSender(self, fastPathSender):
        """
        @param fastPathSender: {tpkt.FastPathSender}
        @note: implement tpkt.IFastPathListener
        """
        self._fastPathSender = fastPathSender

    def sendPDU(self, pduMessage):
        """
        @summary: Send a PDU data to transport layer
        @param pduMessage: PDU message
        """
        log.debug(u'PDULayer.sendPDU()')
        self._transport.send(data.PDU(self._transport.getUserId(), pduMessage))

    def sendDataPDU(self, pduData):
        """
        @summary: Send an PDUData to transport layer
        @param pduData: PDU data message
        """
        log.debug(u'PDULayer.sendDataPDU()')
        self.sendPDU(data.DataPDU(pduData, self._shareId))


def uncompressedToBgra(data, width, height, bpp):
    """
    @summary: Uncompressed surface bits (RDP_CODEC_ID_NONE): bottom-up rows of
    32 (BGRX), 24 (BGR), 16 (RGB565) or 15 (RGB555) bit pixels -> top-down BGRA
    (FreeRDP gdi_get_pixel_format + FREERDP_FLIP_VERTICAL)
    @return: {bytes | None}
    """
    from numpy import empty, frombuffer, uint16, uint8
    size = (bpp + 7) // 8
    need = width * height * size
    if size not in (2, 3, 4) or len(data) < need:
        return None
    src = frombuffer(data, dtype=uint8, count=need).reshape(height, width, size)[::-1]
    out = empty((height, width, 4), dtype=uint8)
    if size == 4:
        out[...] = src
    elif size == 3:
        out[..., :3] = src
    else:
        v = src[..., 0].astype(uint16) | (src[..., 1].astype(uint16) << 8)
        if bpp == 16:
            r, g, b = (v >> 11) & 0x1F, (v >> 5) & 0x3F, v & 0x1F
            out[..., 1] = ((g << 2) | (g >> 4)).astype(uint8)
        else:
            r, g, b = (v >> 10) & 0x1F, (v >> 5) & 0x1F, v & 0x1F
            out[..., 1] = ((g << 3) | (g >> 2)).astype(uint8)
        out[..., 2] = ((r << 3) | (r >> 2)).astype(uint8)
        out[..., 0] = ((b << 3) | (b >> 2)).astype(uint8)
    out[..., 3] = 0xFF
    return out.tobytes()


class Client(PDULayer):
    """
    @summary: Client automata of PDU layer
    """

    def __init__(self, listener):
        """
        @param listener: PDUClientListener
        """
        PDULayer.__init__(self)
        self._listener = listener
        self._fastPathFragBuf = bytearray()
        self._fastPathFragType = None
        # RemoteApp: window orders of the orders updates (rail.WindowOrderParser)
        self._ordersHandler = None
        self._railEnabled = False
        # desktop composition (Aero) allowed: FreeRDP AllowDesktopComposition, see setVisualEffects
        self._desktopComposition = True
        # desktop size of the last Demand Active PDU
        self._serverDesktopSize = None

    def connect(self):
        """
        @summary: Connect message in client automata
        """
        self._gccCore = self._transport.getGCCClientSettings().CS_CORE
        self.setNextState(self.recvDemandActivePDU)
        #check if client support fast path message
        self._clientFastPathSupported = False

    def close(self):
        """
        @summary: Send PDU close packet and call close method on transport method
        """
        self.stopSurfaceWorker()
        self._transport.close()
        #self.sendDataPDU(data.ShutdownRequestPDU())

    def recvDemandActivePDU(self, s):
        """
        @summary: Receive demand active PDU which contains 
        Server capabilities. In this version of RDPY only
        Restricted group of capabilities are used.
        Send Confirm Active PDU
        Send Finalize PDU
        Wait Server Synchronize PDU
        @param s: Stream
        """
        log.debug(u'PDULayer.recvDemandActivePDU()')
        pdu = data.PDU()
        s.readType(pdu)

        if pdu.shareControlHeader.pduType.value == data.PDUType.PDUTYPE_SERVER_REDIR_PKT:
            log.debug(u'Received server redirection PDU during connection sequence')
            self._handleServerRedirection(pdu.pduMessage)
            return

        if pdu.shareControlHeader.pduType.value == data.PDUType.PDUTYPE_DEACTIVATEALLPDU:
            log.debug(u'Received DeactivateAll PDU, waiting for new DemandActive')
            return

        if pdu.shareControlHeader.pduType.value != data.PDUType.PDUTYPE_DEMANDACTIVEPDU:
            #not a blocking error because in deactive reactive sequence 
            #input can be send too but ignored
            log.debug(u'recvDemandActivePDU() Ignore message type %s during connection sequence' % hex(
                pdu.shareControlHeader.pduType.value))
            return

        self._shareId = pdu.pduMessage.shareId.value

        for cap in pdu.pduMessage.capabilitySets._array:
            self._serverCapabilities[cap.capabilitySetType] = cap

        # The server decides the desktop size (FreeRDP rdp_read_bitmap_capability_set):
        # confirm it, e.g. after a display control resize without the graphics pipeline
        # (deactivation-reactivation sequence with the new size). Read from the PDU: the
        # dictionary above is keyed by the type objects, not their values.
        for cap in pdu.pduMessage.capabilitySets._array:
            if cap.capabilitySetType.value != caps.CapsType.CAPSTYPE_BITMAP:
                continue
            try:
                width, height = cap.capability.desktopWidth.value, cap.capability.desktopHeight.value
            except AttributeError:
                break
            if width and height:
                self._serverDesktopSize = (width, height)
                if (width, height) != (self._gccCore.desktopWidth.value, self._gccCore.desktopHeight.value):
                    log.info(u'the server set the desktop size to %dx%d' % (width, height))
                    self._gccCore.desktopWidth.value = width
                    self._gccCore.desktopHeight.value = height
            break

        #secure checksum cap here maybe protocol (another) design error
        self._transport._enableSecureCheckSum = bool(self._serverCapabilities[
                                                         caps.CapsType.CAPSTYPE_GENERAL].capability.extraFlags & caps.GeneralExtraFlag.ENC_SALTED_CHECKSUM)

        self.sendConfirmActivePDU()
        #send synchronize
        self.sendClientFinalizeSynchronizePDU()
        self.setNextState(self.recvServerSynchronizePDU)

    def recvServerSynchronizePDU(self, s):
        """
        @summary: Receive from server 
        Wait Control Cooperate PDU
        @param s: Stream from transport layer
        """
        log.debug(u'PDULayer.recvServerSynchronizePDU()')
        pdu = data.PDU()
        s.readType(pdu)
        if pdu.shareControlHeader.pduType.value == data.PDUType.PDUTYPE_DEACTIVATEALLPDU:
            log.debug(u'Received DeactivateAll during sync, restarting capability exchange')
            self.setNextState(self.recvDemandActivePDU)
            return
        if pdu.shareControlHeader.pduType.value != data.PDUType.PDUTYPE_DATAPDU or pdu.pduMessage.shareDataHeader.pduType2.value != data.PDUType2.PDUTYPE2_SYNCHRONIZE:
            #not a blocking error because in deactive reactive sequence 
            #input can be send too but ignored
            log.debug(u'recvServerSynchronizePDU() Ignore message type %s during connection sequence' % hex(
                pdu.shareControlHeader.pduType.value))
            return

        self.setNextState(self.recvServerControlCooperatePDU)

    def recvServerControlCooperatePDU(self, s):
        """
        @summary: Receive control cooperate PDU from server
        Wait Control Granted PDU
        @param s: Stream from transport layer
        """
        log.debug(u'PDULayer.recvServerControlCooperatePDU()')
        pdu = data.PDU()
        s.readType(pdu)
        if pdu.shareControlHeader.pduType.value == data.PDUType.PDUTYPE_DEACTIVATEALLPDU:
            log.debug(u'Received DeactivateAll during control cooperate, restarting capability exchange')
            self.setNextState(self.recvDemandActivePDU)
            return
        if pdu.shareControlHeader.pduType.value != data.PDUType.PDUTYPE_DATAPDU or pdu.pduMessage.shareDataHeader.pduType2.value != data.PDUType2.PDUTYPE2_CONTROL or pdu.pduMessage.pduData.action.value != data.Action.CTRLACTION_COOPERATE:
            #not a blocking error because in deactive reactive sequence 
            #input can be send too but ignored
            log.debug(u'recvServerControlCooperatePDU() Ignore message type %s during connection sequence' % hex(
                pdu.shareControlHeader.pduType.value))
            return

        self.setNextState(self.recvServerControlGrantedPDU)

    def recvServerControlGrantedPDU(self, s):
        """
        @summary: Receive last control PDU the granted control PDU
        Wait Font map PDU
        @param s: Stream from transport layer
        """
        log.debug(u'PDULayer.recvServerControlGrantedPDU()')
        pdu = data.PDU()
        s.readType(pdu)
        if pdu.shareControlHeader.pduType.value == data.PDUType.PDUTYPE_DEACTIVATEALLPDU:
            log.debug(u'Received DeactivateAll during control granted, restarting capability exchange')
            self.setNextState(self.recvDemandActivePDU)
            return
        if pdu.shareControlHeader.pduType.value != data.PDUType.PDUTYPE_DATAPDU or pdu.pduMessage.shareDataHeader.pduType2.value != data.PDUType2.PDUTYPE2_CONTROL or pdu.pduMessage.pduData.action.value != data.Action.CTRLACTION_GRANTED_CONTROL:
            #not a blocking error because in deactive reactive sequence 
            #input can be send too but ignored
            log.debug(u'recvServerControlGrantedPDU() Ignore message type %s during connection sequence' % hex(
                pdu.shareControlHeader.pduType.value))
            return

        self.setNextState(self.recvServerFontMapPDU)

    def recvServerFontMapPDU(self, s):
        """
        @summary: Last useless connection packet from server to client
        Wait any PDU
        @param s: Stream from transport layer
        """
        log.debug(u'PDULayer.recvServerFontMapPDU()')
        pdu = data.PDU()
        s.readType(pdu)
        if pdu.shareControlHeader.pduType.value == data.PDUType.PDUTYPE_DEACTIVATEALLPDU:
            log.debug(u'Received DeactivateAll during font map, restarting capability exchange')
            self.setNextState(self.recvDemandActivePDU)
            return
        if pdu.shareControlHeader.pduType.value != data.PDUType.PDUTYPE_DATAPDU or pdu.pduMessage.shareDataHeader.pduType2.value != data.PDUType2.PDUTYPE2_FONTMAP:
            #not a blocking error because in deactive reactive sequence 
            #input can be send too but ignored
            log.debug(u'recvServerFontMapPDU() Ignore message type %s during connection sequence' % hex(
                pdu.shareControlHeader.pduType.value))
            return

        # Send SuppressOutputPDU with ALLOW_DISPLAY_UPDATES
        # Required by GNOME Remote Desktop to start sending graphics
        self._sendSuppressOutput()

        self.setNextState(self.recvPDU)
        #here i'm connected
        self._listener.onReady()

    def recvPDU(self, s):
        """
        @summary: Main receive function after connection sequence
        @param s: Stream from transport layer
        """
        pdus = ArrayType(data.PDU)
        s.readType(pdus)
        for pdu in pdus:
            if pdu.shareControlHeader.pduType.value == data.PDUType.PDUTYPE_DATAPDU:
                self.readDataPDU(pdu.pduMessage)
            elif pdu.shareControlHeader.pduType.value == data.PDUType.PDUTYPE_DEACTIVATEALLPDU:
                #use in deactivation-reactivation sequence
                #next state is either a capabilities re exchange or disconnection
                #https://msdn.microsoft.com/en-us/library/cc240454.aspx
                self.setNextState(self.recvDemandActivePDU)
            elif pdu.shareControlHeader.pduType.value == data.PDUType.PDUTYPE_SERVER_REDIR_PKT:
                log.debug(u'Received server redirection PDU')
                self._handleServerRedirection(pdu.pduMessage)

    def recvFastPath(self, secFlag, fastPathS):
        """
        @summary: Implement IFastPathListener interface
        Fast path is needed by RDP 8.0
        Manually parses FastPath updates with fragment reassembly.
        @param fastPathS: {Stream} that contain fast path data
        @param secFlag: {SecFlags}
        """
        from struct import unpack_from
        rawData = fastPathS.getvalue()[fastPathS.pos:]
        offset = 0

        while offset < len(rawData):
            if offset + 1 > len(rawData):
                break
            updateHeader = rawData[offset]
            offset += 1

            updateCode = updateHeader & 0x0f
            fragmentation = (updateHeader >> 4) & 0x03
            compression = (updateHeader >> 6) & 0x03

            # Read compressionFlags if compression is indicated
            if compression & data.FastPathOutputCompression.FASTPATH_OUTPUT_COMPRESSION_USED:
                if offset + 1 > len(rawData):
                    break
                # compressionFlags = rawData[offset]
                offset += 1

            if offset + 2 > len(rawData):
                break
            size = unpack_from('<H', rawData, offset)[0]
            offset += 2

            if offset + size > len(rawData):
                break
            updatePayload = rawData[offset:offset + size]
            offset += size

            # Fragment reassembly (MS-RDPBCGR 2.2.9.1.2.1)
            FRAG_SINGLE = 0
            FRAG_LAST = 1
            FRAG_FIRST = 2
            FRAG_NEXT = 3

            if fragmentation == FRAG_FIRST:
                self._fastPathFragBuf = bytearray(updatePayload)
                self._fastPathFragType = updateCode
                continue
            elif fragmentation == FRAG_NEXT:
                self._fastPathFragBuf.extend(updatePayload)
                continue
            elif fragmentation == FRAG_LAST:
                self._fastPathFragBuf.extend(updatePayload)
                updatePayload = bytes(self._fastPathFragBuf)
                updateCode = self._fastPathFragType if self._fastPathFragType is not None else updateCode
                self._fastPathFragBuf = bytearray()
                self._fastPathFragType = None
            # else FRAG_SINGLE: use updatePayload as-is

            self._dispatchFastPathUpdate(updateCode, updatePayload)

    def _dispatchFastPathUpdate(self, updateCode, payload):
        """Dispatch a complete (reassembled) FastPath update."""
        if updateCode == data.FastPathUpdateType.FASTPATH_UPDATETYPE_ORDERS and \
                self._ordersHandler is not None and len(payload) >= 2:
            # TS_FP_UPDATE_ORDERS: numberOrders (2 bytes) + orders (RemoteApp window orders)
            self._ordersHandler.parseOrders(payload, 2, unpack_from('<H', payload, 0)[0])
        elif updateCode == data.FastPathUpdateType.FASTPATH_UPDATETYPE_ORDERS:
            if not getattr(self, '_ordersWarned', False):
                self._ordersWarned = True
                log.warning(u'the server sent drawing orders although none was announced: '
                            u'they are not drawn')
        if updateCode == data.FastPathUpdateType.FASTPATH_UPDATETYPE_BITMAP:
            try:
                pduData = data.FastPathBitmapUpdateDataPDU()
                s = Stream(payload)
                s.readType(pduData)
                self._listener.onUpdate(pduData.rectangles._array)
            except Exception as e:
                log.warning(u'Failed to parse bitmap update: %s' % e)
        elif updateCode == data.FastPathUpdateType.FASTPATH_UPDATETYPE_PTR_NULL:
            self._listener.onPointerHide()
        elif updateCode == data.FastPathUpdateType.FASTPATH_UPDATETYPE_PTR_DEFAULT:
            self._listener.onPointerDefault()
        elif updateCode == data.FastPathUpdateType.FASTPATH_UPDATETYPE_COLOR:
            try:
                ud = data.FastPathColorPointerPDU()
                s = Stream(payload)
                s.readType(ud)
                self._listener.onPointerUpdate(
                    24, ud.cacheIndex.value,
                    ud.hotSpotX.value, ud.hotSpotY.value,
                    ud.width.value, ud.height.value,
                    ud.andMaskData.value, ud.xorMaskData.value
                )
            except Exception as e:
                log.warning(u'Failed to parse color pointer update: %s' % e)
        elif updateCode == data.FastPathUpdateType.FASTPATH_UPDATETYPE_CACHED:
            try:
                ud = data.FastPathCachedPointerPDU()
                s = Stream(payload)
                s.readType(ud)
                self._listener.onPointerCached(ud.cacheIndex.value)
            except Exception as e:
                log.warning(u'Failed to parse cached pointer update: %s' % e)
        elif updateCode == data.FastPathUpdateType.FASTPATH_UPDATETYPE_POINTER:
            try:
                ud = data.FastPathPointerUpdatePDU()
                s = Stream(payload)
                s.readType(ud)
                self._listener.onPointerUpdate(
                    ud.xorBpp.value, ud.cacheIndex.value,
                    ud.hotSpotX.value, ud.hotSpotY.value,
                    ud.width.value, ud.height.value,
                    ud.andMaskData.value, ud.xorMaskData.value
                )
            except Exception as e:
                log.warning(u'Failed to parse pointer update: %s' % e)
        elif updateCode == data.FastPathUpdateType.FASTPATH_UPDATETYPE_SURFCMDS:
            try:
                self._handleSurfaceCommands(payload)
            except Exception as e:
                log.warning(u'Failed to handle surface commands: %s' % e)

    def readDataPDU(self, dataPDU):
        """
        @summary: read a data PDU object
        @param dataPDU: DataPDU object
        """
        log.debug(u'PDULayer.readDataPDU()')
        if dataPDU.shareDataHeader.pduType2.value == data.PDUType2.PDUTYPE2_SET_ERROR_INFO_PDU:
            #ignore 0 error code because is not an error code
            if dataPDU.pduData.errorInfo.value == 0:
                return
            errorCode = dataPDU.pduData.errorInfo.value
            errorMessage = u'Unknown code %s' % hex(errorCode)
            if errorCode in data.ErrorInfo._MESSAGES_:
                errorMessage = data.ErrorInfo._MESSAGES_[errorCode]
            log.error(u'INFO PDU : %s' % errorMessage)
            onErrorInfo = getattr(self._listener, 'onErrorInfo', None)
            if onErrorInfo is not None:
                onErrorInfo(errorCode, errorMessage)

        elif dataPDU.shareDataHeader.pduType2.value == data.PDUType2.PDUTYPE2_SHUTDOWN_DENIED:
            #may be an event to ask to user
            self._transport.close()
        elif dataPDU.shareDataHeader.pduType2.value == data.PDUType2.PDUTYPE2_SAVE_SESSION_INFO:
            #handle session event
            onSessionInfo = getattr(self._listener, 'onSessionInfo', None)
            if onSessionInfo is not None:
                try:
                    onSessionInfo(dataPDU.pduData.infoType.value, bytes(dataPDU.pduData.infoData.value))
                except Exception as e:
                    log.debug(u'Save Session Info not decoded: %s' % e)
            self._listener.onSessionReady()
        elif dataPDU.shareDataHeader.pduType2.value == data.PDUType2.PDUTYPE2_UPDATE:
            self.readUpdateDataPDU(dataPDU.pduData)

    def readUpdateDataPDU(self, updateDataPDU):
        """
        @summary: Read an update data PDU data
        dispatch update data
        @param: {UpdateDataPDU} object
        """
        log.debug(u'PDULayer.readUpdateDataPDU()')
        if updateDataPDU.updateType.value == data.UpdateType.UPDATETYPE_BITMAP:
            self._listener.onUpdate(updateDataPDU.updateData.rectangles._array)
        elif updateDataPDU.updateType.value == data.UpdateType.UPDATETYPE_ORDERS and \
                self._ordersHandler is not None:
            # TS_UPDATE_ORDERS_PDU_DATA: pad2Octets, numberOrders, pad2Octets, orders
            from struct import unpack_from
            raw = getattr(getattr(updateDataPDU.updateData, '_value', None), 'value', None)
            if raw is not None and len(raw) >= 6:
                raw = bytes(raw)
                self._ordersHandler.parseOrders(raw, 6, unpack_from('<H', raw, 2)[0])

    def sendConfirmActivePDU(self):
        """
        @summary: Send all client capabilities
        """
        log.debug(u'PDULayer.sendConfirmActivePDU()')
        #init general capability
        generalCapability = self._clientCapabilities[caps.CapsType.CAPSTYPE_GENERAL].capability
        generalCapability.osMajorType.value = caps.MajorType.OSMAJORTYPE_WINDOWS
        generalCapability.osMinorType.value = caps.MinorType.OSMINORTYPE_WINDOWS_NT
        generalCapability.extraFlags.value = (caps.GeneralExtraFlag.LONG_CREDENTIALS_SUPPORTED |
                                              caps.GeneralExtraFlag.NO_BITMAP_COMPRESSION_HDR |
                                              caps.GeneralExtraFlag.AUTORECONNECT_SUPPORTED)
        if self._fastPathSender is not None:
            generalCapability.extraFlags.value |= caps.GeneralExtraFlag.FASTPATH_OUTPUT_SUPPORTED
        generalCapability.refreshRectSupport.value = 1
        generalCapability.suppressOutputSupport.value = 1

        #init bitmap capability
        bitmapCapability = self._clientCapabilities[caps.CapsType.CAPSTYPE_BITMAP].capability
        bitmapCapability.preferredBitsPerPixel.value = getattr(self, '_colorDepth', 32)
        bitmapCapability.desktopWidth = self._gccCore.desktopWidth
        bitmapCapability.desktopHeight = self._gccCore.desktopHeight
        bitmapCapability.desktopResizeFlag.value = 0x0001

        #init order capability
        orderCapability = self._clientCapabilities[caps.CapsType.CAPSTYPE_ORDER].capability
        orderCapability.orderFlags.value = (caps.OrderFlag.NEGOTIATEORDERSUPPORT |
                                            caps.OrderFlag.ZEROBOUNDSDELTASSUPPORT |
                                            caps.OrderFlag.COLORINDEXSUPPORT |
                                            caps.OrderFlag.ORDERFLAGS_EXTRA_FLAGS)
        orderCapability.textANSICodePage.value = 0x04e4
        # NO drawing order is advertised. The client used to announce DstBlt,
        # PatBlt and ScrBlt (and alternate secondary frame markers) but never
        # drew fast-path / slow-path ORDERS updates: in the legacy mode (colour
        # depth below 32 bits, no graphics pipeline) Windows then painted fills
        # and screen-to-screen copies with orders that were dropped, leaving
        # black blocks. With an empty orderSupport array the server must send
        # everything as bitmap updates (MS-RDPBCGR 2.2.7.1.3), which are decoded.
        for idx in range(len(orderCapability.orderSupport._array)):
            orderCapability.orderSupport._array[idx].value = 0
        orderCapability.orderSupportExFlags.value = 0

        #init bitmap cache rev2 capability
        bmpCacheCap = self._clientCapabilities[caps.CapsType.CAPSTYPE_BITMAPCACHE_REV2].capability
        bmpCacheCap.cacheFlags.value = caps.BitmapCache2Capability.ALLOW_CACHE_WAITING_LIST_FLAG
        bmpCacheCap.numCellCaches.value = 5
        bmpCacheCap.bitmapCache0CellInfo.value = 0x258
        bmpCacheCap.bitmapCache1CellInfo.value = 0x258
        bmpCacheCap.bitmapCache2CellInfo.value = 0x800
        bmpCacheCap.bitmapCache3CellInfo.value = 0x1000
        bmpCacheCap.bitmapCache4CellInfo.value = 0x800

        #init pointer capability
        pointerCap = self._clientCapabilities[caps.CapsType.CAPSTYPE_POINTER].capability
        pointerCap.colorPointerFlag.value = 1
        pointerCap.colorPointerCacheSize.value = 20
        pointerCap.pointerCacheSize.value = 20

        #init brush capability
        brushCap = self._clientCapabilities[caps.CapsType.CAPSTYPE_BRUSH].capability
        brushCap.brushSupportLevel.value = caps.BrushSupport.BRUSH_COLOR_8x8

        #init sound capability
        soundCap = self._clientCapabilities[caps.CapsType.CAPSTYPE_SOUND].capability
        soundCap.soundFlags.value = caps.SoundFlag.SOUND_BEEPS_FLAG

        #init input capability
        inputCapability = self._clientCapabilities[caps.CapsType.CAPSTYPE_INPUT].capability
        inputCapability.inputFlags.value = caps.InputFlags.INPUT_FLAG_SCANCODES | caps.InputFlags.INPUT_FLAG_MOUSEX | caps.InputFlags.INPUT_FLAG_UNICODE
        inputCapability.keyboardLayout = self._gccCore.kbdLayout
        inputCapability.keyboardType = self._gccCore.keyboardType
        inputCapability.keyboardSubType = self._gccCore.keyboardSubType
        inputCapability.keyboardFunctionKey = self._gccCore.keyboardFnKeys
        inputCapability.imeFileName = self._gccCore.imeFileName

        #init virtual channel capability
        vcCap = self._clientCapabilities[caps.CapsType.CAPSTYPE_VIRTUALCHANNEL].capability
        vcCap.VCChunkSize.value = 1600

        #init RAIL (Remote Programs) capability
        railCap = self._clientCapabilities[caps.CapsType.CAPSTYPE_RAIL].capability
        railCap.railSupportLevel.value = (caps.RemoteProgramsCapability.RAIL_LEVEL_SUPPORTED |
                                          caps.RemoteProgramsCapability.RAIL_LEVEL_DOCKED_LANGBAR_SUPPORTED |
                                          caps.RemoteProgramsCapability.RAIL_LEVEL_SHELL_INTEGRATION_SUPPORTED |
                                          caps.RemoteProgramsCapability.RAIL_LEVEL_LANGUAGE_IME_SYNC_SUPPORTED |
                                          caps.RemoteProgramsCapability.RAIL_LEVEL_SERVER_TO_CLIENT_IME_SYNC_SUPPORTED |
                                          caps.RemoteProgramsCapability.RAIL_LEVEL_HIDE_MINIMIZED_APPS_SUPPORTED |
                                          caps.RemoteProgramsCapability.RAIL_LEVEL_WINDOW_CLOAKING_SUPPORTED |
                                          caps.RemoteProgramsCapability.RAIL_LEVEL_HANDSHAKE_EX_SUPPORTED)

        #RemoteApp: window list capability (MS-RDPERP 2.2.1.1.2, FreeRDP RemoteWndSupportLevel)
        if self._railEnabled:
            if caps.CapsType.CAPSTYPE_WINDOW not in self._clientCapabilities:
                self._clientCapabilities[caps.CapsType.CAPSTYPE_WINDOW] = caps.Capability(caps.WindowListCapability())
            windowCap = self._clientCapabilities[caps.CapsType.CAPSTYPE_WINDOW].capability
            windowCap.wndSupportLevel.value = (caps.WindowListCapability.TS_WINDOW_LEVEL_SUPPORTED |
                                               caps.WindowListCapability.TS_WINDOW_LEVEL_SUPPORTED_EX)
            windowCap.numIconCaches.value = 3
            windowCap.numIconCacheEntries.value = 12

        #init desktop composition capability (FreeRDP: compDeskSupportLevel follows AllowDesktopComposition)
        compDeskCap = self._clientCapabilities[caps.CapsType.CAPSETTYPE_COMPDESK].capability
        compDeskCap.compDeskSupportLevel.value = (
            caps.DesktopCompositionCapability.COMPDESK_SUPPORTED if self._desktopComposition
            else caps.DesktopCompositionCapability.COMPDESK_NOT_SUPPORTED)

        #init multifragment update - large buffer for GFX
        multiFragCap = self._clientCapabilities[caps.CapsType.CAPSETTYPE_MULTIFRAGMENTUPDATE].capability
        multiFragCap.MaxRequestSize.value = 0x3F0000

        #init surface commands capability
        surfCmdsCap = self._clientCapabilities[caps.CapsType.CAPSETTYPE_SURFACE_COMMANDS].capability
        surfCmdsCap.cmdFlags.value = (caps.SurfaceCommandsCapability.SURFCMDS_SET_SURFACE_BITS |
                                      caps.SurfaceCommandsCapability.SURFCMDS_STREAM_SURFACE_BITS |
                                      caps.SurfaceCommandsCapability.SURFCMDS_FRAME_MARKER)

        #init large pointer capability
        largePointerCap = self._clientCapabilities[caps.CapsType.CAPSETTYPE_LARGE_POINTER].capability
        largePointerCap.largePointerSupportFlags.value = caps.LargePointerCapability.LARGE_POINTER_FLAG_96x96

        #init bitmap codecs capability (NSCodec + RemoteFX)
        self._clientCapabilities[caps.CapsType.CAPSETTYPE_BITMAP_CODECS] = caps.Capability(
            caps.BitmapCodecsCapability.buildClientCodecs())

        #init frame acknowledge capability
        frameAckCap = self._clientCapabilities[caps.CapsType.CAPSSETTYPE_FRAME_ACKNOWLEDGE].capability
        frameAckCap.maxUnacknowledgedFrameCount.value = 2

        #init share capability with actual user channel ID
        shareCap = self._clientCapabilities[caps.CapsType.CAPSTYPE_SHARE].capability
        shareCap.nodeId.value = self._transport.getUserId()

        #make active PDU packet
        confirmActivePDU = data.ConfirmActivePDU()
        confirmActivePDU.shareId.value = self._shareId
        confirmActivePDU.capabilitySets._array = list(self._clientCapabilities.values())
        self.sendPDU(confirmActivePDU)

    def sendClientFinalizeSynchronizePDU(self):
        """
        @summary: send a synchronize PDU from client to server
        """
        log.debug(u'PDULayer.sendClientFinalizeSynchronizePDU()')
        synchronizePDU = data.SynchronizeDataPDU(self._transport.getChannelId())
        self.sendDataPDU(synchronizePDU)

        #ask for cooperation
        controlCooperatePDU = data.ControlDataPDU(data.Action.CTRLACTION_COOPERATE)
        self.sendDataPDU(controlCooperatePDU)

        #request control
        controlRequestPDU = data.ControlDataPDU(data.Action.CTRLACTION_REQUEST_CONTROL)
        self.sendDataPDU(controlRequestPDU)

        #TODO persistent key list https://msdn.microsoft.com/en-us/library/cc240494.aspx

        #deprecated font list pdu
        fontListPDU = data.FontListDataPDU()
        self.sendDataPDU(fontListPDU)

    def sendInputEvents(self, pointerEvents):
        """
        @summary: send client input events
        @param pointerEvents: list of pointer events
        """
        log.debug(u'PDULayer.sendInputEvents()')
        pdu = data.ClientInputEventPDU()
        pdu.slowPathInputEvents._array = [data.SlowPathInputEvent(x) for x in pointerEvents]
        self.sendDataPDU(pdu)

    def _sendSuppressOutput(self):
        """
        @summary: Send SuppressOutputPDU with ALLOW_DISPLAY_UPDATES.
        Required by GNOME Remote Desktop to start sending graphics.
        """
        log.debug(u'PDULayer._sendSuppressOutput()')
        suppressPDU = data.SupressOutputDataPDU()
        suppressPDU.allowDisplayUpdates.value = data.Display.ALLOW_DISPLAY_UPDATES
        suppressPDU.desktopRect.left.value = 0
        suppressPDU.desktopRect.top.value = 0
        suppressPDU.desktopRect.right.value = self._gccCore.desktopWidth.value
        suppressPDU.desktopRect.bottom.value = self._gccCore.desktopHeight.value
        self.sendDataPDU(suppressPDU)

    def requestFullRefresh(self):
        """Request a full-screen refresh to try to recover from an H.264 freeze.

        Sends SUPPRESS_DISPLAY_UPDATES followed immediately by
        ALLOW_DISPLAY_UPDATES.  Some RDP servers respond by restarting their
        display stream with a new key frame; others (notably Windows with
        RDPGFX H.264) ignore this and continue with the existing GOP.

        The decoder is NOT reset before this call (see drdynvc._onAvcNoOutput):
        the existing decoder keeps its SPS/PPS context so it can decode the
        server's next IDR frame even if SPS is not re-sent.
        """
        if not hasattr(self, '_gccCore'):
            return
        log.debug(u'PDULayer.requestFullRefresh()')
        try:
            suppressPDU = data.SupressOutputDataPDU()
            suppressPDU.allowDisplayUpdates.value = data.Display.SUPPRESS_DISPLAY_UPDATES
            self.sendDataPDU(suppressPDU)

            allowPDU = data.SupressOutputDataPDU()
            allowPDU.allowDisplayUpdates.value = data.Display.ALLOW_DISPLAY_UPDATES
            allowPDU.desktopRect.left.value = 0
            allowPDU.desktopRect.top.value = 0
            allowPDU.desktopRect.right.value = self._gccCore.desktopWidth.value
            allowPDU.desktopRect.bottom.value = self._gccCore.desktopHeight.value
            self.sendDataPDU(allowPDU)
        except Exception as e:
            log.debug(u'PDULayer.requestFullRefresh error: %s' % e)

    def _handleSurfaceCommands(self, surfData):
        """
        @summary: Parse surface commands from fast path, decode bitmaps (NSCodec),
        deliver them to the display, and acknowledge frame markers.
        Heavy codec decodes (NSCodec) are offloaded to the Twisted thread
        pool so the reactor stays responsive for audio and input.
        @param surfData: raw bytes of surface command data
        @see: MS-RDPBCGR 2.2.9.1.2.1.10
        """
        from struct import unpack_from
        from rdpy.protocol.rdp.nscodec import decode_nscodec
        from twisted.internet import reactor, threads

        offset = 0
        while offset + 2 <= len(surfData):
            cmdType = unpack_from('<H', surfData, offset)[0]
            offset += 2

            if cmdType == data.SurfaceCommand.CMDTYPE_FRAME_MARKER:
                # frameAction(2) + frameId(4) = 6 bytes
                if offset + 6 > len(surfData):
                    break
                frameAction = unpack_from('<H', surfData, offset)[0]
                frameId = unpack_from('<I', surfData, offset + 2)[0]
                offset += 6
                if frameAction == data.FrameMarkerAction.FRAME_END:
                    # acknowledged once the frame's bitmaps are decoded (in order)
                    self._surfaceQueue(('ack', frameId))

            elif (cmdType == data.SurfaceCommand.CMDTYPE_SET_SURFACE_BITS or
                  cmdType == data.SurfaceCommand.CMDTYPE_STREAM_SURFACE_BITS):
                # destLeft(2) + destTop(2) + destRight(2) + destBottom(2) = 8
                # TS_BITMAP_DATA_EX: bpp(1) + flags(1) + reserved(1) + codecID(1) + width(2) + height(2) + bitmapDataLength(4) = 12
                # Total header after cmdType: 20 bytes
                if offset + 20 > len(surfData):
                    break
                destLeft = unpack_from('<H', surfData, offset)[0]
                destTop = unpack_from('<H', surfData, offset + 2)[0]
                destRight = unpack_from('<H', surfData, offset + 4)[0]
                destBottom = unpack_from('<H', surfData, offset + 6)[0]

                bpp = surfData[offset + 8]
                flags = surfData[offset + 9]
                # reserved = surfData[offset + 10]
                codecID = surfData[offset + 11]
                width = unpack_from('<H', surfData, offset + 12)[0]
                height = unpack_from('<H', surfData, offset + 14)[0]
                bitmapDataLength = unpack_from('<I', surfData, offset + 16)[0]
                offset += 20

                # EX_COMPRESSED_BITMAP_HEADER_PRESENT: a 24-byte TS_COMPRESSED_BITMAP_HEADER_EX
                # comes BEFORE bitmapData and is NOT counted in bitmapDataLength
                # (MS-RDPBCGR 2.2.9.2.1.1, FreeRDP update_recv_surfcmd_bitmap_ex).
                # Subtracting it cut the end of every bitmap and shifted the next
                # commands: black / garbled 64x64 blocks in the legacy mode.
                if flags & 0x01:
                    offset += 24

                if offset + bitmapDataLength > len(surfData):
                    log.warning(u'Surface bits data truncated')
                    break

                bitmapData = surfData[offset:offset + bitmapDataLength]
                offset += bitmapDataLength

                if codecID in (0, 1):
                    # 0 uncompressed, 1 NSCodec: decoded on the surface worker,
                    # strictly in arrival order (FreeRDP decodes surface bits in
                    # order: out-of-order tiles left stale / black blocks)
                    self._surfaceQueue(('bits', codecID, bytes(bitmapData), width, height, bpp,
                                        destLeft, destTop, destRight, destBottom))
                else:
                    log.warning(u'Unsupported surface codec: %d' % codecID)
                    continue
            else:
                log.debug(u'Unknown surface command type: %s' % hex(cmdType))
                break

    def _surfaceQueue(self, item):
        """
        @summary: Queue a surface command for the surface worker (one thread,
        FIFO): bitmaps are decoded and shown, and frames acknowledged, in the
        order the server sent them
        """
        worker = getattr(self, '_surfaceWorker', None)
        if worker is None:
            from threading import Thread
            from rdpy.core.compat import queue
            self._surfaceItems = queue.Queue()
            worker = Thread(target=self._surfaceWorkerLoop, name=u'rdp-surface-bits')
            worker.daemon = True  # never keeps the application alive
            self._surfaceWorker = worker
            worker.start()
        self._surfaceItems.put(item)

    def stopSurfaceWorker(self):
        """@summary: Stop the surface worker (connection closed); queued work is dropped"""
        if getattr(self, '_surfaceWorker', None) is not None:
            self._surfaceStopped = True
            self._surfaceItems.put(None)
            self._surfaceWorker = None

    def _surfaceWorkerLoop(self):
        from twisted.internet import reactor
        from rdpy.protocol.rdp.nscodec import decode_nscodec
        from numpy import frombuffer, uint8
        items = self._surfaceItems
        while True:
            item = items.get()
            if item is None or getattr(self, '_surfaceStopped', False):
                break
            try:
                if item[0] == 'ack':
                    reactor.callFromThread(self._sendFrameAcknowledge, item[1])
                    continue
                _, codecID, bitmapData, width, height, bpp, left, top, right, bottom = item
                # Both are drawn flipped vertically, as FreeRDP gdi_surface_bits
                # (FREERDP_FLIP_VERTICAL for RDP_CODEC_ID_NSCODEC and _NONE)
                if codecID == 1:
                    raw = decode_nscodec(bitmapData, width, height)
                    if raw is None:
                        log.warning(u'surface bits: NSCodec bitmap %dx%d not decoded' % (width, height))
                        continue
                    pixels = frombuffer(raw, dtype=uint8).reshape(height, width, 4)[::-1].tobytes()
                else:
                    pixels = uncompressedToBgra(bitmapData, width, height, bpp)
                    if pixels is None:
                        log.warning(u'surface bits: unsupported uncompressed %d bpp bitmap' % bpp)
                        continue
                bpp = 32
                if hasattr(self._listener, '_onGfxBitmap'):
                    reactor.callFromThread(self._listener._onGfxBitmap, left, top, right, bottom,
                                           width, height, bpp, 'gfx', pixels)
            except Exception as e:
                log.warning(u'surface bits decode error: %r' % (e,))

    def _sendFrameAcknowledge(self, frameId):
        """
        @summary: Send frame acknowledge PDU for GFX frame marker
        @param frameId: frame ID to acknowledge
        """
        log.debug(u'PDULayer._sendFrameAcknowledge(frameId=%d)' % frameId)
        frameAckData = data.FrameAcknowledgeDataPDU(frameId)
        self.sendDataPDU(frameAckData)

    def _handleServerRedirection(self, redirPDU):
        """
        @summary: Handle server redirection PDU
        @param redirPDU: ServerRedirectionPDU object
        """
        log.debug(u'Server redirection requested')
        if hasattr(self._listener, 'onRedirect'):
            self._listener.onRedirect(redirPDU)


class Server(PDULayer):
    """
    @summary: Server Automata of PDU layer
    """

    def __init__(self, listener):
        """
        @param listener: PDUServerListener
        """
        PDULayer.__init__(self)
        self._listener = listener
        #fast path layer
        self._fastPathSender = None

    def connect(self):
        """
        @summary: Connect message for server automata
        """
        self.sendDemandActivePDU()
        self.setNextState(self.recvConfirmActivePDU)

    def recvConfirmActivePDU(self, s):
        """
        @summary: Receive confirm active PDU from client
        Capabilities exchange
        Wait Client Synchronize PDU
        @param s: Stream
        """
        log.debug(u'PDULayer.recvConfirmActivePDU()')
        pdu = data.PDU()
        s.readType(pdu)

        if pdu.shareControlHeader.pduType.value != data.PDUType.PDUTYPE_CONFIRMACTIVEPDU:
            #not a blocking error because in deactive reactive sequence 
            #input can be send too but ignored
            log.debug(u'recvConfirmActivePDU() Ignore message type %s during connection sequence' % hex(
                pdu.shareControlHeader.pduType.value))
            return

        for cap in pdu.pduMessage.capabilitySets._array:
            self._clientCapabilities[cap.capabilitySetType] = cap

        #find use full flag
        self._clientFastPathSupported = bool(self._clientCapabilities[
                                                 caps.CapsType.CAPSTYPE_GENERAL].capability.extraFlags.value & caps.GeneralExtraFlag.FASTPATH_OUTPUT_SUPPORTED)

        #secure checksum cap here maybe protocol (another) design error
        self._transport._enableSecureCheckSum = bool(self._clientCapabilities[
                                                         caps.CapsType.CAPSTYPE_GENERAL].capability.extraFlags & caps.GeneralExtraFlag.ENC_SALTED_CHECKSUM)

        self.setNextState(self.recvClientSynchronizePDU)

    def recvClientSynchronizePDU(self, s):
        """
        @summary: Receive from client 
        Wait Control Cooperate PDU
        @param s: Stream from transport layer
        """
        log.debug(u'PDULayer.recvClientSynchronizePDU()')
        pdu = data.PDU()
        s.readType(pdu)
        if pdu.shareControlHeader.pduType.value != data.PDUType.PDUTYPE_DATAPDU or pdu.pduMessage.shareDataHeader.pduType2.value != data.PDUType2.PDUTYPE2_SYNCHRONIZE:
            #not a blocking error because in deactive reactive sequence 
            #input can be send too but ignored
            log.debug(u'recvClientSynchronizePDU() Ignore message type %s during connection sequence' % hex(
                pdu.shareControlHeader.pduType.value))
            return
        self.setNextState(self.recvClientControlCooperatePDU)

    def recvClientControlCooperatePDU(self, s):
        """
        @summary: Receive control cooperate PDU from client
        Wait Control Request PDU
        @param s: Stream from transport layer
        """
        log.debug(u'PDULayer.recvClientControlCooperatePDU()')
        pdu = data.PDU()
        s.readType(pdu)
        if pdu.shareControlHeader.pduType.value != data.PDUType.PDUTYPE_DATAPDU or pdu.pduMessage.shareDataHeader.pduType2.value != data.PDUType2.PDUTYPE2_CONTROL or pdu.pduMessage.pduData.action.value != data.Action.CTRLACTION_COOPERATE:
            #not a blocking error because in deactive reactive sequence 
            #input can be send too but ignored
            log.debug(u'recvClientControlCooperatePDU() Ignore message type %s during connection sequence' % hex(
                pdu.shareControlHeader.pduType.value))
            return
        self.setNextState(self.recvClientControlRequestPDU)

    def recvClientControlRequestPDU(self, s):
        """
        @summary: Receive last control PDU the request control PDU from client
        Wait Font List PDU
        @param s: Stream from transport layer
        """
        log.debug(u'PDULayer.recvClientControlRequestPDU()')
        pdu = data.PDU()
        s.readType(pdu)
        if pdu.shareControlHeader.pduType.value != data.PDUType.PDUTYPE_DATAPDU or pdu.pduMessage.shareDataHeader.pduType2.value != data.PDUType2.PDUTYPE2_CONTROL or pdu.pduMessage.pduData.action.value != data.Action.CTRLACTION_REQUEST_CONTROL:
            #not a blocking error because in deactive reactive sequence 
            #input can be send too but ignored
            log.debug(u'recvClientControlRequestPDU() Ignore message type %s during connection sequence' % hex(
                pdu.shareControlHeader.pduType.value))
            return
        self.setNextState(self.recvClientFontListPDU)

    def recvClientFontListPDU(self, s):
        """
        @summary: Last synchronize packet from client to server
        Send Server Finalize PDUs
        Wait any PDU
        @param s: Stream from transport layer
        """
        log.debug(u'PDULayer.recvClientFontListPDU()')
        pdu = data.PDU()
        s.readType(pdu)
        if pdu.shareControlHeader.pduType.value != data.PDUType.PDUTYPE_DATAPDU or pdu.pduMessage.shareDataHeader.pduType2.value != data.PDUType2.PDUTYPE2_FONTLIST:
            #not a blocking error because in deactive reactive sequence 
            #input can be send but ignored
            log.debug(u'recvClientFontListPDU() Ignore message type %s during connection sequence' % hex(
                pdu.shareControlHeader.pduType.value))
            return

        #finalize server
        self.sendServerFinalizeSynchronizePDU()
        self.setNextState(self.recvPDU)
        #now i'm ready
        self._listener.onReady()

    def recvPDU(self, s):
        """
        @summary: Main receive function after connection sequence
        @param s: Stream from transport layer
        """
        log.debug(u'PDULayer.recvPDU()')
        pdu = data.PDU()
        s.readType(pdu)
        if pdu.shareControlHeader.pduType.value == data.PDUType.PDUTYPE_DATAPDU:
            self.readDataPDU(pdu.pduMessage)

    def readDataPDU(self, dataPDU):
        """
        @summary: read a data PDU object
        @param dataPDU: DataPDU object
        """
        log.debug(u'PDULayer.readDataPDU()')
        if dataPDU.shareDataHeader.pduType2.value == data.PDUType2.PDUTYPE2_SET_ERROR_INFO_PDU:
            errorMessage = u'Unknown code %s' % hex(dataPDU.pduData.errorInfo.value)
            if data.ErrorInfo._MESSAGES_.has_key(dataPDU.pduData.errorInfo):
                errorMessage = data.ErrorInfo._MESSAGES_[dataPDU.pduData.errorInfo]
            log.error(u'INFO PDU : %s' % errorMessage)

        elif dataPDU.shareDataHeader.pduType2.value == data.PDUType2.PDUTYPE2_INPUT:
            self._listener.onSlowPathInput(dataPDU.pduData.slowPathInputEvents._array)

        elif dataPDU.shareDataHeader.pduType2.value == data.PDUType2.PDUTYPE2_SHUTDOWN_REQUEST:
            log.debug(u'Receive Shutdown Request')
            self._transport.close()

    def recvFastPath(self, fastPathS):
        """
        @summary: Implement IFastPathListener interface
        Fast path is needed by RDP 8.0
        @param fastPathS: Stream that contain fast path data
        """
        log.debug(u'PDULayer.readFlashPath()')
        pass

    def sendDemandActivePDU(self):
        """
        @summary: Send server capabilities server automata PDU
        """
        log.debug(u'PDULayer.sendDemandActivePDU()')
        #init general capability
        generalCapability = self._serverCapabilities[caps.CapsType.CAPSTYPE_GENERAL].capability
        generalCapability.osMajorType.value = caps.MajorType.OSMAJORTYPE_WINDOWS
        generalCapability.osMinorType.value = caps.MinorType.OSMINORTYPE_WINDOWS_NT
        generalCapability.extraFlags.value = caps.GeneralExtraFlag.LONG_CREDENTIALS_SUPPORTED | caps.GeneralExtraFlag.NO_BITMAP_COMPRESSION_HDR | caps.GeneralExtraFlag.FASTPATH_OUTPUT_SUPPORTED | caps.GeneralExtraFlag.ENC_SALTED_CHECKSUM

        inputCapability = self._serverCapabilities[caps.CapsType.CAPSTYPE_INPUT].capability
        inputCapability.inputFlags.value = caps.InputFlags.INPUT_FLAG_SCANCODES | caps.InputFlags.INPUT_FLAG_MOUSEX

        demandActivePDU = data.DemandActivePDU()
        demandActivePDU.shareId.value = self._shareId
        demandActivePDU.capabilitySets._array = list(self._serverCapabilities.values())
        self.sendPDU(demandActivePDU)

    def sendServerFinalizeSynchronizePDU(self):
        """
        @summary: Send last synchronize packet from server to client
        """
        log.debug(u'PDULayer.sendServerFinalizeSynchronizePDU()')
        synchronizePDU = data.SynchronizeDataPDU(self._transport.getChannelId())
        self.sendDataPDU(synchronizePDU)

        #ask for cooperation
        controlCooperatePDU = data.ControlDataPDU(data.Action.CTRLACTION_COOPERATE)
        self.sendDataPDU(controlCooperatePDU)

        #request control
        controlRequestPDU = data.ControlDataPDU(data.Action.CTRLACTION_GRANTED_CONTROL)
        self.sendDataPDU(controlRequestPDU)

        #TODO persistent key list https://msdn.microsoft.com/en-us/library/cc240494.aspx

        #deprecated font list pdu
        fontMapPDU = data.FontMapDataPDU()
        self.sendDataPDU(fontMapPDU)

    def sendPDU(self, pduMessage):
        """
        @summary: Send a PDU data to transport layer
        @param pduMessage: PDU message
        """
        log.debug(u'PDULayer.sendPDU()')
        PDULayer.sendPDU(self, pduMessage)
        #restart capabilities exchange in case of deactive reactive sequence
        if isinstance(pduMessage, data.DeactiveAllPDU):
            self.sendDemandActivePDU()
            self.setNextState(self.recvConfirmActivePDU)

    def sendBitmapUpdatePDU(self, bitmapDatas):
        """
        @summary: Send bitmap update data
        @param bitmapDatas: List of data.BitmapData
        """
        log.debug(u'PDULayer.sendBitmapUpdatePDU()')
        #check bitmap header for client that want it (very old client)
        if self._clientCapabilities[
            caps.CapsType.CAPSTYPE_GENERAL].capability.extraFlags.value & caps.GeneralExtraFlag.NO_BITMAP_COMPRESSION_HDR:
            for bitmapData in bitmapDatas:
                if bitmapData.flags.value & data.BitmapFlag.BITMAP_COMPRESSION:
                    bitmapData.flags.value |= data.BitmapFlag.NO_BITMAP_COMPRESSION_HDR

        if self._clientFastPathSupported and self._fastPathSender is not None:
            #fast path case
            fastPathUpdateDataPDU = data.FastPathBitmapUpdateDataPDU()
            fastPathUpdateDataPDU.rectangles._array = bitmapDatas
            self._fastPathSender.sendFastPath(0, data.FastPathUpdatePDU(fastPathUpdateDataPDU))
        else:
            #slow path case
            updateDataPDU = data.BitmapUpdateDataPDU()
            updateDataPDU.rectangles._array = bitmapDatas
            self.sendDataPDU(data.UpdateDataPDU(updateDataPDU))
