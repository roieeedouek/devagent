/**
 * Sample TypeScript file for chunker/search tests.
 */

import { Request, Response } from 'express';

export interface User {
  id: number;
  name: string;
  email: string;
  status: 'active' | 'inactive';
}

export interface CreateUserDto {
  name: string;
  email: string;
}

export class UserService {
  private readonly users: Map<number, User> = new Map();
  private nextId = 1;

  create(dto: CreateUserDto): User {
    const user: User = {
      id: this.nextId++,
      name: dto.name,
      email: dto.email,
      status: 'active',
    };
    this.users.set(user.id, user);
    return user;
  }

  findById(id: number): User | undefined {
    return this.users.get(id);
  }

  deactivate(id: number): boolean {
    const user = this.findById(id);
    if (!user) return false;
    user.status = 'inactive';
    return true;
  }
}

export class AuthController {
  constructor(private readonly userService: UserService) {}

  async login(req: Request, res: Response): Promise<void> {
    const { userId } = req.body as { userId: number };
    const user = this.userService.findById(userId);
    if (!user) {
      res.status(404).json({ error: 'User not found' });
      return;
    }
    const token = generateToken(user.id);
    res.json({ token });
  }
}

export function generateToken(userId: number): string {
  return `token_${userId}_${Date.now()}`;
}

export function validateToken(token: string): number | null {
  const match = token.match(/^token_(\d+)_/);
  return match ? parseInt(match[1], 10) : null;
}
