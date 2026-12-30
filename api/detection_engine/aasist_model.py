"""Minimal inference-only AASIST architecture matching clovaai/aasist.

The module names, tensor operations, and AASIST configuration mirror the
official MIT-licensed ``models/AASIST.py`` implementation. It contains no
training/data-loader dependencies.
"""

from __future__ import annotations

import random

import numpy as np
import torch
from torch import Tensor, nn
from torch.nn import functional as F


class GraphAttentionLayer(nn.Module):
    def __init__(self, in_dim: int, out_dim: int, temperature: float = 1.0) -> None:
        super().__init__()
        self.att_proj = nn.Linear(in_dim, out_dim)
        self.att_weight = nn.Parameter(torch.empty(out_dim, 1))
        self.proj_with_att = nn.Linear(in_dim, out_dim)
        self.proj_without_att = nn.Linear(in_dim, out_dim)
        self.bn = nn.BatchNorm1d(out_dim)
        self.input_drop = nn.Dropout(0.2)
        self.act = nn.SELU(inplace=True)
        self.temp = temperature

    def forward(self, x: Tensor) -> Tensor:
        x = self.input_drop(x)
        n = x.size(1)
        pair = x.unsqueeze(2).expand(-1, -1, n, -1) * x.unsqueeze(1).expand(-1, n, -1, -1)
        att = torch.matmul(torch.tanh(self.att_proj(pair)), self.att_weight) / self.temp
        att = F.softmax(att, dim=-2).squeeze(-1)
        x = self.proj_with_att(torch.matmul(att, x)) + self.proj_without_att(x)
        shape = x.size()
        x = self.bn(x.reshape(-1, shape[-1])).reshape(shape)
        return self.act(x)


class HtrgGraphAttentionLayer(nn.Module):
    def __init__(self, in_dim: int, out_dim: int, temperature: float) -> None:
        super().__init__()
        self.proj_type1 = nn.Linear(in_dim, in_dim)
        self.proj_type2 = nn.Linear(in_dim, in_dim)
        self.att_proj = nn.Linear(in_dim, out_dim)
        self.att_projM = nn.Linear(in_dim, out_dim)
        self.att_weight11 = nn.Parameter(torch.empty(out_dim, 1))
        self.att_weight22 = nn.Parameter(torch.empty(out_dim, 1))
        self.att_weight12 = nn.Parameter(torch.empty(out_dim, 1))
        self.att_weightM = nn.Parameter(torch.empty(out_dim, 1))
        self.proj_with_att = nn.Linear(in_dim, out_dim)
        self.proj_without_att = nn.Linear(in_dim, out_dim)
        self.proj_with_attM = nn.Linear(in_dim, out_dim)
        self.proj_without_attM = nn.Linear(in_dim, out_dim)
        self.bn = nn.BatchNorm1d(out_dim)
        self.input_drop = nn.Dropout(0.2)
        self.act = nn.SELU(inplace=True)
        self.temp = temperature

    def _attention(self, x: Tensor, n1: int, n2: int) -> Tensor:
        n = x.size(1)
        pair = x.unsqueeze(2).expand(-1, -1, n, -1) * x.unsqueeze(1).expand(-1, n, -1, -1)
        projected = torch.tanh(self.att_proj(pair))
        board = torch.zeros_like(projected[..., :1])
        board[:, :n1, :n1] = torch.matmul(projected[:, :n1, :n1], self.att_weight11)
        board[:, n1:, n1:] = torch.matmul(projected[:, n1:, n1:], self.att_weight22)
        board[:, :n1, n1:] = torch.matmul(projected[:, :n1, n1:], self.att_weight12)
        board[:, n1:, :n1] = torch.matmul(projected[:, n1:, :n1], self.att_weight12)
        return F.softmax(board / self.temp, dim=-2).squeeze(-1)

    def _master_attention(self, x: Tensor, master: Tensor) -> Tensor:
        att = torch.matmul(torch.tanh(self.att_projM(x * master)), self.att_weightM)
        return F.softmax(att / self.temp, dim=-2).squeeze(-1)

    def forward(self, x1: Tensor, x2: Tensor, master: Tensor | None = None):
        n1, n2 = x1.size(1), x2.size(1)
        x = torch.cat([self.proj_type1(x1), self.proj_type2(x2)], dim=1)
        if master is None:
            master = torch.mean(x, dim=1, keepdim=True)
        x = self.input_drop(x)
        att = self._attention(x, n1, n2)
        master_att = self._master_attention(x, master)
        master = self.proj_with_attM(torch.matmul(master_att.unsqueeze(1), x)) + self.proj_without_attM(master)
        x = self.proj_with_att(torch.matmul(att, x)) + self.proj_without_att(x)
        shape = x.size()
        x = self.act(self.bn(x.reshape(-1, shape[-1])).reshape(shape))
        return x[:, :n1], x[:, n1:n1 + n2], master


class GraphPool(nn.Module):
    def __init__(self, k: float, in_dim: int, p: float) -> None:
        super().__init__()
        self.k = k
        self.sigmoid = nn.Sigmoid()
        self.proj = nn.Linear(in_dim, 1)
        self.drop = nn.Dropout(p) if p > 0 else nn.Identity()

    def forward(self, h: Tensor) -> Tensor:
        scores = self.sigmoid(self.proj(self.drop(h)))
        count = max(int(h.size(1) * self.k), 1)
        _, idx = torch.topk(scores, count, dim=1)
        return torch.gather(h * scores, 1, idx.expand(-1, -1, h.size(-1)))


class SincConv(nn.Module):
    """AASIST fixed mel-spaced sinc filterbank (no learned checkpoint params)."""

    def __init__(self, out_channels: int, kernel_size: int, sample_rate: int = 16000) -> None:
        super().__init__()
        kernel_size += int(kernel_size % 2 == 0)
        hz = np.linspace(0, sample_rate / 2, 257)
        mel = 2595 * np.log10(1 + hz / 700)
        mel_points = np.linspace(mel.min(), mel.max(), out_channels + 1)
        bands = 700 * (10 ** (mel_points / 2595) - 1)
        support = torch.arange(-(kernel_size - 1) / 2, (kernel_size - 1) / 2 + 1)
        bank = torch.zeros(out_channels, kernel_size)
        for i in range(out_channels):
            high, low = bands[i + 1], bands[i]
            high_pass = (2 * high / sample_rate) * np.sinc(2 * high * support.numpy() / sample_rate)
            low_pass = (2 * low / sample_rate) * np.sinc(2 * low * support.numpy() / sample_rate)
            bank[i] = torch.from_numpy(np.hamming(kernel_size) * (high_pass - low_pass))
        # The upstream layer keeps this tensor outside state_dict; it is
        # copied to the waveform's device for each forward pass.
        self.band_pass = bank
        self.out_channels = out_channels
        self.kernel_size = kernel_size

    def forward(self, x: Tensor) -> Tensor:
        return F.conv1d(x, self.band_pass.to(device=x.device, dtype=x.dtype).unsqueeze(1))


class ResidualBlock(nn.Module):
    def __init__(self, channels: tuple[int, int], first: bool = False) -> None:
        super().__init__()
        self.first = first
        if not first:
            self.bn1 = nn.BatchNorm2d(channels[0])
        self.conv1 = nn.Conv2d(channels[0], channels[1], (2, 3), padding=(1, 1), stride=1)
        self.selu = nn.SELU(inplace=True)
        self.bn2 = nn.BatchNorm2d(channels[1])
        self.conv2 = nn.Conv2d(channels[1], channels[1], (2, 3), padding=(0, 1), stride=1)
        self.downsample = channels[0] != channels[1]
        if self.downsample:
            self.conv_downsample = nn.Conv2d(channels[0], channels[1], (1, 3), padding=(0, 1))
        self.mp = nn.MaxPool2d((1, 3))

    def forward(self, x: Tensor) -> Tensor:
        identity = self.conv_downsample(x) if self.downsample else x
        out = x if self.first else self.selu(self.bn1(x))
        # Match the reference implementation: conv1 receives the original x.
        out = self.conv1(x)
        out = self.selu(self.bn2(out))
        out = self.conv2(out) + identity
        return self.mp(out)


class AASISTNetwork(nn.Module):
    """Official AASIST model config used by the supplied ASVspoof2019-LA asset."""

    def __init__(self) -> None:
        super().__init__()
        filts = [70, [1, 32], [32, 32], [32, 64], [64, 64]]
        gat_dims = [64, 32]
        pool_ratios = [0.5, 0.7, 0.5, 0.5]
        temps = [2.0, 2.0, 100.0, 100.0]
        self.conv_time = SincConv(filts[0], 128)
        self.first_bn = nn.BatchNorm2d(1)
        self.drop = nn.Dropout(0.5, inplace=True)
        self.drop_way = nn.Dropout(0.2, inplace=True)
        self.selu = nn.SELU(inplace=True)
        self.encoder = nn.Sequential(
            nn.Sequential(ResidualBlock(filts[1], first=True)),
            nn.Sequential(ResidualBlock(filts[2])),
            nn.Sequential(ResidualBlock(filts[3])),
            nn.Sequential(ResidualBlock(filts[4])),
            nn.Sequential(ResidualBlock(filts[4])),
            nn.Sequential(ResidualBlock(filts[4])),
        )
        self.pos_S = nn.Parameter(torch.randn(1, 23, 64))
        self.master1 = nn.Parameter(torch.randn(1, 1, 64))
        self.master2 = nn.Parameter(torch.randn(1, 1, 64))
        self.GAT_layer_S = GraphAttentionLayer(64, 64, temps[0])
        self.GAT_layer_T = GraphAttentionLayer(64, 64, temps[1])
        self.HtrgGAT_layer_ST11 = HtrgGraphAttentionLayer(64, 32, temps[2])
        self.HtrgGAT_layer_ST12 = HtrgGraphAttentionLayer(32, 32, temps[2])
        self.HtrgGAT_layer_ST21 = HtrgGraphAttentionLayer(64, 32, temps[2])
        self.HtrgGAT_layer_ST22 = HtrgGraphAttentionLayer(32, 32, temps[2])
        self.pool_S = GraphPool(pool_ratios[0], 64, 0.3)
        self.pool_T = GraphPool(pool_ratios[1], 64, 0.3)
        self.pool_hS1 = GraphPool(pool_ratios[2], 32, 0.3)
        self.pool_hT1 = GraphPool(pool_ratios[2], 32, 0.3)
        self.pool_hS2 = GraphPool(pool_ratios[2], 32, 0.3)
        self.pool_hT2 = GraphPool(pool_ratios[2], 32, 0.3)
        self.out_layer = nn.Linear(160, 2)

    def forward(self, waveform: Tensor) -> Tensor:
        x = self.conv_time(waveform.unsqueeze(1)).unsqueeze(1)
        x = self.selu(self.first_bn(F.max_pool2d(torch.abs(x), (3, 3))))
        e = self.encoder(x)
        e_s = torch.max(torch.abs(e), dim=3).values.transpose(1, 2) + self.pos_S
        e_t = torch.max(torch.abs(e), dim=2).values.transpose(1, 2)
        out_s = self.pool_S(self.GAT_layer_S(e_s))
        out_t = self.pool_T(self.GAT_layer_T(e_t))
        out_t1, out_s1, master1 = self.HtrgGAT_layer_ST11(out_t, out_s, self.master1)
        out_s1, out_t1 = self.pool_hS1(out_s1), self.pool_hT1(out_t1)
        t_aug, s_aug, m_aug = self.HtrgGAT_layer_ST12(out_t1, out_s1, master1)
        out_t1, out_s1, master1 = out_t1 + t_aug, out_s1 + s_aug, master1 + m_aug
        out_t2, out_s2, master2 = self.HtrgGAT_layer_ST21(out_t, out_s, self.master2)
        out_s2, out_t2 = self.pool_hS2(out_s2), self.pool_hT2(out_t2)
        t_aug, s_aug, m_aug = self.HtrgGAT_layer_ST22(out_t2, out_s2, master2)
        out_t2, out_s2, master2 = out_t2 + t_aug, out_s2 + s_aug, master2 + m_aug
        out_t = torch.max(self.drop_way(out_t1), self.drop_way(out_t2))
        out_s = torch.max(self.drop_way(out_s1), self.drop_way(out_s2))
        master = torch.max(self.drop_way(master1), self.drop_way(master2))
        hidden = torch.cat([
            torch.max(torch.abs(out_t), dim=1).values, torch.mean(out_t, dim=1),
            torch.max(torch.abs(out_s), dim=1).values, torch.mean(out_s, dim=1),
            master.squeeze(1),
        ], dim=1)
        return self.out_layer(self.drop(hidden))
